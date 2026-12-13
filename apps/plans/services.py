from django.apps import apps
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.cities.services import get_user_current_city
from apps.plans.models import (
    Plan,
    PlanJoinRequest,
    PlanJoinRequestStatusChoices,
    PlanParticipant,
    PlanParticipantRoleChoices,
    PlanStatusChoices,
)
from apps.profiles.services import are_users_blocked


def _notify_user(recipient, actor, category, title, body, reference_type, reference_id):
    if apps.is_installed("apps.notifications"):
        from apps.notifications.services import create_notification

        create_notification(
            recipient=recipient,
            actor=actor,
            category=category,
            title=title,
            body=body,
            reference_type=reference_type,
            reference_id=reference_id,
        )


@transaction.atomic
def create_plan(host, validated_data: dict) -> Plan:
    if validated_data["scheduled_at"] <= timezone.now():
        raise ValidationError({"scheduled_at": "Plan date/time must be in the future."})

    city = validated_data.get("city") or get_user_current_city(host)
    if not city:
        raise ValidationError({"city": "City is required to create a plan."})
    validated_data["city"] = city

    plan = Plan.objects.create(host=host, **validated_data)
    PlanParticipant.objects.create(
        plan=plan,
        user=host,
        role=PlanParticipantRoleChoices.HOST,
        is_active=True,
    )
    return plan


@transaction.atomic
def request_to_join_plan(user, plan_id, message: str = "") -> PlanJoinRequest:
    plan = Plan.objects.select_for_update().filter(id=plan_id).first()
    if not plan:
        raise ValidationError({"plan": "Plan not found."})

    if plan.host_id == user.id:
        raise ValidationError({"plan": "You are already the host of this plan."})
    if plan.status != PlanStatusChoices.OPEN:
        raise ValidationError({"plan": "This plan is not open for new participants."})
    if plan.scheduled_at <= timezone.now():
        raise ValidationError({"plan": "This plan's scheduled time has already passed."})
    if are_users_blocked(user, plan.host):
        raise PermissionDenied("Cannot join this plan.")

    if PlanParticipant.objects.filter(plan=plan, user=user, is_active=True).exists():
        raise ValidationError({"plan": "You are already a participant in this plan."})

    active_count = PlanParticipant.objects.filter(plan=plan, is_active=True).count()
    if active_count >= plan.participant_limit:
        raise ValidationError({"plan": "This plan has reached its participant limit."})

    if PlanJoinRequest.objects.filter(
        plan=plan, requester=user, status=PlanJoinRequestStatusChoices.PENDING
    ).exists():
        raise ValidationError({"plan": "You already have a pending join request for this plan."})

    join_req = PlanJoinRequest.objects.create(
        plan=plan,
        requester=user,
        message=message,
        status=PlanJoinRequestStatusChoices.PENDING,
    )

    _notify_user(
        recipient=plan.host,
        actor=user,
        category="plan_join_request",
        title=f"New join request for '{plan.title}'",
        body=message or "Someone wants to join your plan.",
        reference_type="plan",
        reference_id=plan.id,
    )
    return join_req


@transaction.atomic
def accept_plan_join_request(host_user, plan_id, request_id=None, requester_id=None) -> PlanJoinRequest:
    plan = Plan.objects.select_for_update().filter(id=plan_id).first()
    if not plan:
        raise ValidationError({"plan": "Plan not found."})
    if plan.host_id != host_user.id:
        raise PermissionDenied("Only the plan host can approve join requests.")
    if plan.status not in (PlanStatusChoices.OPEN, PlanStatusChoices.FULL):
        raise ValidationError({"plan": "Cannot approve requests for a cancelled or completed plan."})

    qs = PlanJoinRequest.objects.filter(plan=plan, status=PlanJoinRequestStatusChoices.PENDING)
    if request_id:
        join_req = qs.filter(id=request_id).first()
    elif requester_id:
        join_req = qs.filter(requester_id=requester_id).first()
    else:
        raise ValidationError({"request_id": "Provide request_id or user_id to accept."})

    if not join_req:
        raise ValidationError({"request_id": "Pending join request not found."})

    active_count = PlanParticipant.objects.filter(plan=plan, is_active=True).count()
    if active_count >= plan.participant_limit:
        raise ValidationError({"plan": "Participant limit already reached."})

    join_req.status = PlanJoinRequestStatusChoices.ACCEPTED
    join_req.reviewed_at = timezone.now()
    join_req.save(update_fields=["status", "reviewed_at", "updated_at"])

    PlanParticipant.objects.update_or_create(
        plan=plan,
        user=join_req.requester,
        defaults={"role": PlanParticipantRoleChoices.PARTICIPANT, "is_active": True},
    )

    if active_count + 1 >= plan.participant_limit:
        plan.status = PlanStatusChoices.FULL
        plan.save(update_fields=["status", "updated_at"])

    _notify_user(
        recipient=join_req.requester,
        actor=host_user,
        category="plan_join_request",
        title=f"Request accepted for '{plan.title}'",
        body="Your request to join the plan was accepted!",
        reference_type="plan",
        reference_id=plan.id,
    )
    return join_req


@transaction.atomic
def decline_plan_join_request(host_user, plan_id, request_id=None, requester_id=None) -> PlanJoinRequest:
    plan = Plan.objects.filter(id=plan_id).first()
    if not plan:
        raise ValidationError({"plan": "Plan not found."})
    if plan.host_id != host_user.id:
        raise PermissionDenied("Only the plan host can decline join requests.")

    qs = PlanJoinRequest.objects.filter(plan=plan, status=PlanJoinRequestStatusChoices.PENDING)
    join_req = qs.filter(id=request_id).first() if request_id else qs.filter(requester_id=requester_id).first()
    if not join_req:
        raise ValidationError({"request_id": "Pending join request not found."})

    join_req.status = PlanJoinRequestStatusChoices.DECLINED
    join_req.reviewed_at = timezone.now()
    join_req.save(update_fields=["status", "reviewed_at", "updated_at"])
    return join_req


@transaction.atomic
def leave_plan(user, plan_id) -> Plan:
    plan = Plan.objects.select_for_update().filter(id=plan_id).first()
    if not plan:
        raise ValidationError({"plan": "Plan not found."})
    if plan.host_id == user.id:
        raise ValidationError({"plan": "Plan host cannot leave; cancel the plan instead."})

    participant = PlanParticipant.objects.filter(plan=plan, user=user, is_active=True).first()
    if not participant:
        raise ValidationError({"plan": "You are not an active participant in this plan."})

    participant.is_active = False
    participant.save(update_fields=["is_active", "updated_at"])

    if plan.status == PlanStatusChoices.FULL:
        plan.status = PlanStatusChoices.OPEN
        plan.save(update_fields=["status", "updated_at"])
    return plan


@transaction.atomic
def cancel_plan(user, plan_id) -> Plan:
    plan = Plan.objects.select_for_update().filter(id=plan_id).first()
    if not plan:
        raise ValidationError({"plan": "Plan not found."})
    if plan.host_id != user.id and not user.is_staff:
        raise PermissionDenied("Only the plan host can cancel this plan.")
    if plan.status == PlanStatusChoices.CANCELLED:
        raise ValidationError({"plan": "Plan is already cancelled."})

    plan.status = PlanStatusChoices.CANCELLED
    plan.save(update_fields=["status", "updated_at"])
    return plan

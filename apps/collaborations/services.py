from django.apps import apps
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import AccountModeChoices
from apps.businesses.models import Business
from apps.businesses.permissions import get_business_membership
from apps.collaborations.models import (
    ApplicationStatusChoices,
    CollaborationActivity,
    CollaborationApplication,
    CollaborationInvitation,
    CollaborationOpportunity,
    InvitationStatusChoices,
    OpportunityStatusChoices,
)
from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile
from apps.profiles.services import are_users_blocked

VALID_APPLICATION_TRANSITIONS = {
    ApplicationStatusChoices.SUBMITTED: {
        ApplicationStatusChoices.VIEWED,
        ApplicationStatusChoices.SHORTLISTED,
        ApplicationStatusChoices.ACCEPTED,
        ApplicationStatusChoices.DECLINED,
        ApplicationStatusChoices.WITHDRAWN,
    },
    ApplicationStatusChoices.VIEWED: {
        ApplicationStatusChoices.SHORTLISTED,
        ApplicationStatusChoices.ACCEPTED,
        ApplicationStatusChoices.DECLINED,
        ApplicationStatusChoices.WITHDRAWN,
    },
    ApplicationStatusChoices.SHORTLISTED: {
        ApplicationStatusChoices.ACCEPTED,
        ApplicationStatusChoices.DECLINED,
        ApplicationStatusChoices.WITHDRAWN,
    },
    ApplicationStatusChoices.ACCEPTED: set(),
    ApplicationStatusChoices.DECLINED: set(),
    ApplicationStatusChoices.WITHDRAWN: set(),
}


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


def _create_collab_conversation(opportunity, creator_user, business_user):
    if apps.is_installed("apps.messaging"):
        from apps.messaging.services import get_or_create_context_conversation

        return get_or_create_context_conversation(
            initiator=business_user,
            participants=[business_user, creator_user],
            conversation_type="creator_collaboration",
            opportunity=opportunity,
            business=opportunity.business,
        )
    return None


def _ensure_business_mode_member(user, business: Business):
    if user.active_mode != AccountModeChoices.BUSINESS:
        raise PermissionDenied("Switch to Business mode to manage collaboration opportunities.")
    membership = get_business_membership(user, business)
    if not membership:
        raise PermissionDenied("You are not an authorized member of this business.")
    return membership


@transaction.atomic
def create_opportunity(user, validated_data: dict) -> CollaborationOpportunity:
    business = validated_data["business"]
    _ensure_business_mode_member(user, business)
    if validated_data["application_deadline"] <= timezone.now():
        raise ValidationError({"application_deadline": "Application deadline must be in the future."})

    categories = validated_data.pop("creator_categories", [])
    opp = CollaborationOpportunity.objects.create(created_by=user, **validated_data)
    if categories:
        opp.creator_categories.set(categories)

    CollaborationActivity.objects.create(
        opportunity=opp,
        actor=user,
        action="opportunity_created",
        details={"status": opp.status},
    )
    return opp


@transaction.atomic
def apply_to_opportunity(user, opportunity: CollaborationOpportunity, validated_data: dict) -> CollaborationApplication:
    if user.active_mode != AccountModeChoices.CREATOR:
        raise PermissionDenied("Switch to Creator mode to apply for collaborations.")

    creator = CreatorProfile.objects.filter(
        user=user,
        publication_status=PublicationStatusChoices.PUBLISHED,
    ).first()
    if not creator:
        raise PermissionDenied("An active published Creator profile is required to apply.")

    if opportunity.status != OpportunityStatusChoices.OPEN:
        raise ValidationError({"opportunity": "This opportunity is not open for applications."})

    if timezone.now() > opportunity.application_deadline:
        raise ValidationError({"opportunity": "The application deadline for this opportunity has passed."})

    if get_business_membership(user, opportunity.business):
        raise PermissionDenied("Business team members cannot apply to their own business opportunity.")

    if are_users_blocked(user, opportunity.business.owner):
        raise PermissionDenied("Cannot apply to this opportunity.")

    active_exists = CollaborationApplication.objects.filter(
        opportunity=opportunity,
        creator=creator,
        status__in=[
            ApplicationStatusChoices.SUBMITTED,
            ApplicationStatusChoices.VIEWED,
            ApplicationStatusChoices.SHORTLISTED,
            ApplicationStatusChoices.ACCEPTED,
        ],
    ).exists()
    if active_exists:
        raise ValidationError({"opportunity": "You already have an active application for this opportunity."})

    app_obj = CollaborationApplication.objects.create(
        opportunity=opportunity,
        creator=creator,
        status=ApplicationStatusChoices.SUBMITTED,
        **validated_data,
    )
    CollaborationActivity.objects.create(
        opportunity=opportunity,
        application=app_obj,
        actor=user,
        action="application_submitted",
    )

    if apps.is_installed("apps.notifications"):
        from apps.notifications.services import notify_business_members

        notify_business_members(
            business=opportunity.business,
            category="collaboration_application",
            title=f"New application for {opportunity.title}",
            body=f"{creator.display_name} applied to your collaboration opportunity.",
            reference_type="collaboration_application",
            reference_id=app_obj.id,
        )
    return app_obj


@transaction.atomic
def transition_application_status(
    user,
    application: CollaborationApplication,
    target_status: str,
    decision_note: str = "",
) -> CollaborationApplication:
    current = application.status
    if target_status not in VALID_APPLICATION_TRANSITIONS.get(current, set()):
        raise ValidationError(
            {"status": f"Invalid status transition from '{current}' to '{target_status}'."}
        )

    if target_status == ApplicationStatusChoices.WITHDRAWN:
        if user.active_mode != AccountModeChoices.CREATOR or application.creator.user_id != user.id:
            raise PermissionDenied("Only the applicant creator in Creator mode can withdraw this application.")
    else:
        _ensure_business_mode_member(user, application.opportunity.business)

    application.status = target_status
    application.reviewed_by = user
    application.reviewed_at = timezone.now()
    if decision_note:
        application.decision_note = decision_note
    application.save(update_fields=["status", "reviewed_by", "reviewed_at", "decision_note", "updated_at"])

    CollaborationActivity.objects.create(
        opportunity=application.opportunity,
        application=application,
        actor=user,
        action=f"application_{target_status}",
        details={"from": current, "to": target_status},
    )

    if target_status == ApplicationStatusChoices.ACCEPTED:
        _create_collab_conversation(
            opportunity=application.opportunity,
            creator_user=application.creator.user,
            business_user=user,
        )

    if target_status in (
        ApplicationStatusChoices.SHORTLISTED,
        ApplicationStatusChoices.ACCEPTED,
        ApplicationStatusChoices.DECLINED,
    ):
        _notify_user(
            recipient=application.creator.user,
            actor=user,
            category="collaboration_application",
            title=f"Application {target_status}",
            body=f"Your application for '{application.opportunity.title}' was {target_status}.",
            reference_type="collaboration_application",
            reference_id=application.id,
        )

    return application


@transaction.atomic
def create_collaboration_invitation(user, validated_data: dict) -> CollaborationInvitation:
    business = validated_data["business"]
    creator = validated_data["creator"]
    opportunity = validated_data.get("opportunity")

    _ensure_business_mode_member(user, business)
    if opportunity and opportunity.business_id != business.id:
        raise ValidationError({"opportunity": "Opportunity does not belong to the specified business."})
    if are_users_blocked(user, creator.user):
        raise PermissionDenied("Cannot invite a blocked user.")

    invitation = CollaborationInvitation.objects.create(
        invited_by=user,
        **validated_data,
    )
    _notify_user(
        recipient=creator.user,
        actor=user,
        category="collaboration_invitation",
        title=f"Collaboration invitation from {business.name}",
        body=invitation.message[:200],
        reference_type="collaboration_invitation",
        reference_id=invitation.id,
    )
    return invitation


@transaction.atomic
def respond_to_invitation(user, invitation: CollaborationInvitation, accept: bool) -> CollaborationInvitation:
    if user.active_mode != AccountModeChoices.CREATOR or invitation.creator.user_id != user.id:
        raise PermissionDenied("Only the invited creator in Creator mode can respond to this invitation.")
    if invitation.status != InvitationStatusChoices.PENDING:
        raise ValidationError({"status": "This invitation has already been responded to."})

    invitation.status = (
        InvitationStatusChoices.ACCEPTED if accept else InvitationStatusChoices.DECLINED
    )
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at", "updated_at"])

    if accept and invitation.opportunity and apps.is_installed("apps.messaging"):
        _create_collab_conversation(
            opportunity=invitation.opportunity,
            creator_user=user,
            business_user=invitation.invited_by or invitation.business.owner,
        )

    return invitation

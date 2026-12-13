from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.profiles.services import are_users_blocked
from apps.social.models import ConnectionRequest, ConnectionStatusChoices, UserFollow


def _notify(recipient, actor, category, title, body, reference_type, reference_id):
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


def follow_user(follower, target_user):
    if follower.id == target_user.id:
        raise ValidationError({"user": "You cannot follow yourself."})
    if not target_user.is_active or target_user.is_suspended:
        raise ValidationError({"user": "Target user is not available."})
    if are_users_blocked(follower, target_user):
        raise PermissionDenied("Cannot follow a blocked user.")

    obj, created = UserFollow.objects.get_or_create(follower=follower, following=target_user)
    if created:
        _notify(
            recipient=target_user,
            actor=follower,
            category="follow",
            title="New follower",
            body="Started following you.",
            reference_type="user",
            reference_id=follower.id,
        )
    return obj, created


def unfollow_user(follower, target_user) -> bool:
    deleted, _ = UserFollow.objects.filter(follower=follower, following=target_user).delete()
    return deleted > 0


@transaction.atomic
def send_connection_request(sender, receiver):
    if sender.id == receiver.id:
        raise ValidationError({"user": "You cannot connect with yourself."})
    if not receiver.is_active or receiver.is_suspended:
        raise ValidationError({"user": "Target user is not available."})
    if are_users_blocked(sender, receiver):
        raise PermissionDenied("Cannot connect with a blocked user.")

    receiver_profile = getattr(receiver, "personal_profile", None)
    if receiver_profile and not receiver_profile.allow_connection_requests:
        raise PermissionDenied("This user is not accepting connection requests.")

    existing = ConnectionRequest.objects.filter(
        Q(sender=sender, receiver=receiver) | Q(sender=receiver, receiver=sender),
        status__in=[ConnectionStatusChoices.PENDING, ConnectionStatusChoices.ACCEPTED],
    ).first()
    if existing:
        if existing.status == ConnectionStatusChoices.ACCEPTED:
            raise ValidationError({"user": "You are already connected with this user."})
        raise ValidationError({"user": "A pending connection request already exists between you."})

    req = ConnectionRequest.objects.create(
        sender=sender,
        receiver=receiver,
        status=ConnectionStatusChoices.PENDING,
    )
    _notify(
        recipient=receiver,
        actor=sender,
        category="connection_request",
        title="New connection request",
        body="Sent you a connection request.",
        reference_type="connection_request",
        reference_id=req.id,
    )
    return req


@transaction.atomic
def accept_connection_request(user, conn_req: ConnectionRequest) -> ConnectionRequest:
    if conn_req.receiver_id != user.id:
        raise PermissionDenied("Only the recipient can accept a connection request.")
    if conn_req.status != ConnectionStatusChoices.PENDING:
        raise ValidationError({"status": "Only pending connection requests can be accepted."})
    if are_users_blocked(user, conn_req.sender):
        raise PermissionDenied("Cannot accept request from a blocked user.")

    conn_req.status = ConnectionStatusChoices.ACCEPTED
    conn_req.responded_at = timezone.now()
    conn_req.save(update_fields=["status", "responded_at", "updated_at"])

    _notify(
        recipient=conn_req.sender,
        actor=user,
        category="connection_accepted",
        title="Connection request accepted",
        body="Accepted your connection request.",
        reference_type="connection_request",
        reference_id=conn_req.id,
    )
    return conn_req


@transaction.atomic
def decline_connection_request(user, conn_req: ConnectionRequest) -> ConnectionRequest:
    if conn_req.receiver_id != user.id:
        raise PermissionDenied("Only the recipient can decline a connection request.")
    if conn_req.status != ConnectionStatusChoices.PENDING:
        raise ValidationError({"status": "Only pending connection requests can be declined."})

    conn_req.status = ConnectionStatusChoices.DECLINED
    conn_req.responded_at = timezone.now()
    conn_req.save(update_fields=["status", "responded_at", "updated_at"])
    return conn_req


@transaction.atomic
def cancel_connection_request(user, conn_req: ConnectionRequest) -> ConnectionRequest:
    if conn_req.sender_id != user.id:
        raise PermissionDenied("Only the sender can cancel a connection request.")
    if conn_req.status != ConnectionStatusChoices.PENDING:
        raise ValidationError({"status": "Only pending connection requests can be cancelled."})

    conn_req.status = ConnectionStatusChoices.CANCELLED
    conn_req.responded_at = timezone.now()
    conn_req.save(update_fields=["status", "responded_at", "updated_at"])
    return conn_req

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import Notification, NotificationPreference
from apps.notifications.tasks import dispatch_notification_task


def _build_deep_link(reference_type: str, reference_id) -> str:
    if not reference_type or not reference_id:
        return ""
    mapping = {
        "user": f"shaharvibe://users/{reference_id}",
        "connection_request": f"shaharvibe://connections/{reference_id}",
        "conversation": f"shaharvibe://inbox/{reference_id}",
        "business_enquiry": f"shaharvibe://enquiries/{reference_id}",
        "collaboration_application": f"shaharvibe://collaborations/applications/{reference_id}",
        "collaboration_invitation": f"shaharvibe://collaborations/invitations/{reference_id}",
        "event": f"shaharvibe://events/{reference_id}",
        "plan": f"shaharvibe://plans/{reference_id}",
    }
    return mapping.get(reference_type, "")


def create_notification(
    recipient,
    category: str,
    title: str,
    body: str = "",
    actor=None,
    reference_type: str = "",
    reference_id=None,
    deep_link: str = "",
    group_key: str = "",
):
    if actor and actor.id == recipient.id:
        return None

    prefs, _ = NotificationPreference.objects.get_or_create(user=recipient)
    if not prefs.in_app_enabled or category in (prefs.muted_categories or []):
        return None

    notif = Notification.objects.create(
        recipient=recipient,
        actor=actor,
        category=category,
        title=title[:200],
        body=body,
        reference_type=reference_type,
        reference_id=reference_id,
        deep_link=deep_link or _build_deep_link(reference_type, reference_id),
        group_key=group_key or f"{category}:{reference_type}:{reference_id or ''}",
    )

    notif_id = str(notif.id)
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(lambda: dispatch_notification_task.delay(notif_id))
    else:
        dispatch_notification_task.delay(notif_id)

    return notif


def notify_business_members(business, category: str, title: str, body: str, reference_type: str, reference_id):
    members = business.members.select_related("user").filter(is_active=True)
    for member in members:
        create_notification(
            recipient=member.user,
            category=category,
            title=title,
            body=body,
            reference_type=reference_type,
            reference_id=reference_id,
        )


def mark_notification_read(user, notification: Notification) -> Notification:
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
    return notification


def mark_all_notifications_read(user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True,
        read_at=timezone.now(),
    )

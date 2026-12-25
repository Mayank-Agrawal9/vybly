import logging
from celery import shared_task
from django.core.mail import send_mail

from apps.notifications.models import Notification, NotificationDevice, NotificationPreference
from apps.notifications.providers import get_push_provider

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def dispatch_notification_task(self, notification_id: str):
    notification = Notification.objects.select_related("recipient").filter(id=notification_id).first()
    if not notification:
        return {"status": "not_found"}

    prefs, _ = NotificationPreference.objects.get_or_create(user=notification.recipient)
    if notification.category in (prefs.muted_categories or []):
        return {"status": "muted_by_preference"}

    push_summary = None
    if prefs.push_enabled:
        tokens = list(
            NotificationDevice.objects.filter(
                user=notification.recipient, is_active=True
            ).values_list("device_token", flat=True)
        )
        if tokens:
            unread_count = Notification.objects.filter(
                recipient=notification.recipient, is_read=False
            ).count()
            data_payload = {
                "notification_id": str(notification.id),
                "category": notification.category,
                "reference_type": notification.reference_type,
                "reference_id": str(notification.reference_id) if notification.reference_id else "",
                "deep_link": notification.deep_link,
                "group_key": notification.group_key,
            }
            try:
                provider = get_push_provider()
                result = provider.send_multicast(
                    tokens=tokens,
                    title=notification.title,
                    body=notification.body or notification.title,
                    data=data_payload,
                    badge=unread_count,
                )
                if result.invalid_tokens:
                    NotificationDevice.objects.filter(
                        device_token__in=result.invalid_tokens
                    ).update(is_active=False)
                push_summary = {
                    "success_count": result.success_count,
                    "failure_count": result.failure_count,
                    "deactivated_count": len(result.invalid_tokens),
                }
            except Exception as exc:
                logger.exception("Push dispatch failed for notification %s", notification.id)
                raise self.retry(exc=exc)

    if prefs.email_enabled and notification.recipient.email:
        send_mail(
            subject=notification.title,
            message=notification.body or notification.title,
            from_email=None,
            recipient_list=[notification.recipient.email],
            fail_silently=True,
        )

    return {
        "status": "dispatched",
        "notification_id": str(notification.id),
        "push": push_summary,
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def send_topic_push_task(self, topic: str, title: str, body: str = "", data: dict | None = None):
    try:
        provider = get_push_provider()
        message_id = provider.send_to_topic(topic=topic, title=title, body=body, data=data)
        return {"status": "sent", "topic": topic, "message_id": message_id}
    except Exception as exc:
        logger.exception("Failed topic push to %s", topic)
        raise self.retry(exc=exc)

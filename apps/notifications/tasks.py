import logging
from celery import shared_task
from django.core.mail import send_mail

from apps.notifications.models import Notification, NotificationDevice, NotificationPreference

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def dispatch_notification_task(self, notification_id: str):
    notification = Notification.objects.select_related("recipient").filter(id=notification_id).first()
    if not notification:
        return {"status": "not_found"}

    prefs, _ = NotificationPreference.objects.get_or_create(user=notification.recipient)
    if notification.category in (prefs.muted_categories or []):
        return {"status": "muted_by_preference"}

    if prefs.push_enabled:
        tokens = list(
            NotificationDevice.objects.filter(
                user=notification.recipient, is_active=True
            ).values_list("device_token", flat=True)
        )
        if tokens:
            # Extension point for FCM/APNs push provider integration
            logger.info("Push dispatch queued for %d device(s): %s", len(tokens), notification.title)

    if prefs.email_enabled and notification.recipient.email:
        send_mail(
            subject=notification.title,
            message=notification.body or notification.title,
            from_email=None,
            recipient_list=[notification.recipient.email],
            fail_silently=True,
        )
    return {"status": "dispatched", "notification_id": str(notification.id)}

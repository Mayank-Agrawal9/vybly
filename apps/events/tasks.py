from datetime import timedelta
from celery import shared_task
from django.apps import apps
from django.utils import timezone

from apps.common.models import PublicationStatusChoices
from apps.events.models import EventRSVP, RSVPStatusChoices


@shared_task
def send_upcoming_event_reminders_task():
    if not apps.is_installed("apps.notifications"):
        return {"reminders_sent": 0}
    from apps.notifications.models import Notification
    from apps.notifications.services import create_notification

    now = timezone.now()
    window_end = now + timedelta(hours=24)
    rsvps = EventRSVP.objects.select_related("event", "user").filter(
        status=RSVPStatusChoices.GOING,
        event__publication_status=PublicationStatusChoices.PUBLISHED,
        event__start_datetime__gte=now,
        event__start_datetime__lte=window_end,
    )
    count = 0
    for rsvp in rsvps:
        group_key = f"event_reminder:{rsvp.event_id}"
        if Notification.objects.filter(recipient=rsvp.user, group_key=group_key).exists():
            continue
        notif = create_notification(
            recipient=rsvp.user,
            actor=None,
            category="event_update",
            title=f"Upcoming event: {rsvp.event.title}",
            body=f"Starts at {rsvp.event.start_datetime.strftime('%Y-%m-%d %H:%M')}.",
            reference_type="event",
            reference_id=rsvp.event_id,
            group_key=group_key,
        )
        if notif:
            count += 1
    return {"reminders_sent": count}

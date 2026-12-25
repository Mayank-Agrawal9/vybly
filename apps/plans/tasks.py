from datetime import timedelta
from celery import shared_task
from django.apps import apps
from django.utils import timezone

from apps.plans.models import PlanParticipant, PlanStatusChoices


@shared_task
def send_upcoming_plan_reminders_task():
    if not apps.is_installed("apps.notifications"):
        return {"reminders_sent": 0}
    from apps.notifications.models import Notification
    from apps.notifications.services import create_notification

    now = timezone.now()
    window_end = now + timedelta(hours=12)
    participants = PlanParticipant.objects.select_related("plan", "user").filter(
        is_active=True,
        plan__status__in=[PlanStatusChoices.OPEN, PlanStatusChoices.FULL],
        plan__scheduled_at__gte=now,
        plan__scheduled_at__lte=window_end,
    )
    count = 0
    for p in participants:
        group_key = f"plan_reminder:{p.plan_id}"
        if Notification.objects.filter(recipient=p.user, group_key=group_key).exists():
            continue
        notif = create_notification(
            recipient=p.user,
            actor=None,
            category="plan_join_request",
            title=f"Upcoming plan: {p.plan.title}",
            body=f"Scheduled for {p.plan.scheduled_at.strftime('%Y-%m-%d %H:%M')}.",
            reference_type="plan",
            reference_id=p.plan_id,
            group_key=group_key,
        )
        if notif:
            count += 1
    return {"reminders_sent": count}

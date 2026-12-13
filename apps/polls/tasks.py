from celery import shared_task
from django.utils import timezone

from apps.polls.models import Poll


@shared_task
def close_expired_polls_task():
    now = timezone.now()
    updated = Poll.objects.filter(is_active=True, expires_at__lte=now).update(is_active=False)
    return {"closed_polls": updated}

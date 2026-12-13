from celery import shared_task
from django.utils import timezone

from apps.collaborations.models import CollaborationOpportunity, OpportunityStatusChoices


@shared_task
def close_expired_collaboration_opportunities_task():
    now = timezone.now()
    updated = CollaborationOpportunity.objects.filter(
        status=OpportunityStatusChoices.OPEN,
        application_deadline__lt=now,
    ).update(status=OpportunityStatusChoices.CLOSED)
    return {"closed_opportunities": updated}

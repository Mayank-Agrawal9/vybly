from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError

from apps.businesses.models import Business
from apps.community.models import Post
from apps.creators.models import CreatorProfile
from apps.events.models import Event
from apps.plans.models import Plan
from apps.reports.models import (
    ContentReport,
    ReportStatusChoices,
    ReportTargetTypeChoices,
)

User = get_user_model()


def create_content_report(reporter, target_type: str, target_id, reason: str, description: str = "") -> ContentReport:
    target_map = {
        ReportTargetTypeChoices.USER: ("reported_user", User),
        ReportTargetTypeChoices.BUSINESS: ("reported_business", Business),
        ReportTargetTypeChoices.CREATOR: ("reported_creator", CreatorProfile),
        ReportTargetTypeChoices.POST: ("reported_post", Post),
        ReportTargetTypeChoices.EVENT: ("reported_event", Event),
        ReportTargetTypeChoices.PLAN: ("reported_plan", Plan),
    }

    if target_type not in target_map:
        raise ValidationError({"target_type": "Unsupported report target_type."})

    fk_field, model_cls = target_map[target_type]
    target_obj = model_cls.objects.filter(id=target_id).first()
    if not target_obj:
        raise ValidationError({"target_id": f"{target_type.title()} not found."})

    if target_type == ReportTargetTypeChoices.USER and target_obj.id == reporter.id:
        raise ValidationError({"target_id": "You cannot report yourself."})

    dup = ContentReport.objects.filter(
        reporter=reporter,
        target_type=target_type,
        status__in=[ReportStatusChoices.PENDING, ReportStatusChoices.UNDER_REVIEW],
        **{fk_field: target_obj},
    ).exists()
    if dup:
        raise ValidationError({"detail": "You already have an open report for this item."})

    return ContentReport.objects.create(
        reporter=reporter,
        target_type=target_type,
        reason=reason,
        description=description,
        **{fk_field: target_obj},
    )

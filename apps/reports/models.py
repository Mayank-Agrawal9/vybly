from django.conf import settings
from django.db import models

from apps.businesses.models import Business
from apps.common.models import UUIDTimeStampedModel
from apps.community.models import Post
from apps.creators.models import CreatorProfile
from apps.events.models import Event
from apps.plans.models import Plan


class ReportTargetTypeChoices(models.TextChoices):
    USER = "user", "User"
    BUSINESS = "business", "Business"
    CREATOR = "creator", "Creator"
    POST = "post", "Post"
    EVENT = "event", "Event"
    PLAN = "plan", "Plan"


class ReportReasonChoices(models.TextChoices):
    SPAM = "spam", "Spam or Misleading"
    HARASSMENT = "harassment", "Harassment or Abuse"
    INAPPROPRIATE = "inappropriate", "Inappropriate Content"
    MISINFORMATION = "misinformation", "Misinformation"
    SCAM = "scam", "Scam or Fraud"
    OTHER = "other", "Other"


class ReportStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    UNDER_REVIEW = "under_review", "Under Review"
    ACTION_TAKEN = "action_taken", "Action Taken"
    DISMISSED = "dismissed", "Dismissed"


class ContentReport(UUIDTimeStampedModel):
    """
    User-submitted report against a User, Business, Creator, Post, Event, or Plan.
    """

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_reports",
    )
    target_type = models.CharField(
        max_length=20,
        choices=ReportTargetTypeChoices.choices,
        db_index=True,
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reports_against",
    )
    reported_business = models.ForeignKey(
        Business, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reported_creator = models.ForeignKey(
        CreatorProfile, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reported_post = models.ForeignKey(
        Post, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reported_event = models.ForeignKey(
        Event, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reported_plan = models.ForeignKey(
        Plan, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reason = models.CharField(max_length=30, choices=ReportReasonChoices.choices)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=ReportStatusChoices.choices,
        default=ReportStatusChoices.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "target_type", "created_at"]),
            models.Index(fields=["reporter", "created_at"]),
        ]

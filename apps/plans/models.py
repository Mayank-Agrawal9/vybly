from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.cities.models import City
from apps.common.models import UUIDTimeStampedModel
from apps.places.models import Place


class PlanVisibilityChoices(models.TextChoices):
    PUBLIC = "public", "Public"
    PRIVATE = "private", "Private"


class PlanStatusChoices(models.TextChoices):
    OPEN = "open", "Open"
    FULL = "full", "Full"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class PlanParticipantRoleChoices(models.TextChoices):
    HOST = "host", "Host"
    PARTICIPANT = "participant", "Participant"


class PlanJoinRequestStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    ACCEPTED = "accepted", "Accepted"
    DECLINED = "declined", "Declined"
    CANCELLED = "cancelled", "Cancelled"


class Plan(UUIDTimeStampedModel):
    """
    User-created casual invitation to join an activity (e.g., 'Saturday 9 PM - Sarafa food walk').
    Strictly separate from organized Events and never exposes private live location.
    """

    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hosted_plans",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    place = models.ForeignKey(
        Place,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plans",
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="plans")
    area = models.CharField(max_length=120, blank=True)
    scheduled_at = models.DateTimeField(db_index=True)
    participant_limit = models.PositiveSmallIntegerField(default=4)
    visibility = models.CharField(
        max_length=20,
        choices=PlanVisibilityChoices.choices,
        default=PlanVisibilityChoices.PUBLIC,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=PlanStatusChoices.choices,
        default=PlanStatusChoices.OPEN,
        db_index=True,
    )

    class Meta:
        ordering = ["scheduled_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(participant_limit__gte=2),
                name="plan_min_participant_limit",
            )
        ]
        indexes = [
            models.Index(fields=["city", "visibility", "status", "scheduled_at"]),
            models.Index(fields=["host", "status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.city.name})"


class PlanParticipant(UUIDTimeStampedModel):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="plan_participations",
    )
    role = models.CharField(
        max_length=20,
        choices=PlanParticipantRoleChoices.choices,
        default=PlanParticipantRoleChoices.PARTICIPANT,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plan", "user"], name="unique_plan_participant")
        ]
        indexes = [models.Index(fields=["plan", "is_active"])]


class PlanJoinRequest(UUIDTimeStampedModel):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="join_requests")
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="plan_join_requests",
    )
    message = models.CharField(max_length=300, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PlanJoinRequestStatusChoices.choices,
        default=PlanJoinRequestStatusChoices.PENDING,
        db_index=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "requester"],
                condition=Q(status="pending"),
                name="unique_pending_plan_join_request",
            )
        ]
        indexes = [models.Index(fields=["plan", "status"])]

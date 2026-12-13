from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.businesses.models import Business
from apps.cities.models import City
from apps.common.models import UUIDTimeStampedModel
from apps.creators.models import CreatorCategory, CreatorProfile


class CompensationTypeChoices(models.TextChoices):
    PAID = "paid", "Paid"
    BARTER = "barter", "Barter"
    NEGOTIABLE = "negotiable", "Negotiable"
    UNPAID = "unpaid", "Unpaid"


class OpportunityStatusChoices(models.TextChoices):
    DRAFT = "draft", "Draft"
    OPEN = "open", "Open"
    PAUSED = "paused", "Paused"
    CLOSED = "closed", "Closed"
    COMPLETED = "completed", "Completed"


class ApplicationStatusChoices(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    VIEWED = "viewed", "Viewed"
    SHORTLISTED = "shortlisted", "Shortlisted"
    ACCEPTED = "accepted", "Accepted"
    DECLINED = "declined", "Declined"
    WITHDRAWN = "withdrawn", "Withdrawn"


class InvitationStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    ACCEPTED = "accepted", "Accepted"
    DECLINED = "declined", "Declined"
    CANCELLED = "cancelled", "Cancelled"


class CollaborationCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Collaboration categories"

    def __str__(self):
        return self.name


class CollaborationOpportunity(UUIDTimeStampedModel):
    """
    Campaign or collaboration brief posted by a Business for local Creators.
    Does not process payments, wallets, or escrow.
    """

    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="collaboration_opportunities",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_collaborations",
    )
    collaboration_category = models.ForeignKey(
        CollaborationCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="opportunities",
    )
    creator_categories = models.ManyToManyField(
        CreatorCategory,
        blank=True,
        related_name="collaboration_opportunities",
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="collaboration_opportunities")
    title = models.CharField(max_length=200)
    description = models.TextField()
    goal = models.TextField(blank=True)
    is_onsite_required = models.BooleanField(default=False)
    deliverables = models.TextField()
    compensation_type = models.CharField(
        max_length=20,
        choices=CompensationTypeChoices.choices,
        default=CompensationTypeChoices.NEGOTIABLE,
    )
    compensation_details = models.TextField(blank=True)
    application_deadline = models.DateTimeField(db_index=True)
    terms = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=OpportunityStatusChoices.choices,
        default=OpportunityStatusChoices.OPEN,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Collaboration opportunities"
        indexes = [
            models.Index(fields=["city", "status", "application_deadline"]),
            models.Index(fields=["business", "status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.business.name})"


class CollaborationApplication(UUIDTimeStampedModel):
    opportunity = models.ForeignKey(
        CollaborationOpportunity,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="collaboration_applications",
    )
    pitch = models.TextField()
    proposed_deliverables = models.TextField(blank=True)
    portfolio_links = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatusChoices.choices,
        default=ApplicationStatusChoices.SUBMITTED,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_collaboration_applications",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["opportunity", "creator"],
                condition=Q(status__in=["submitted", "viewed", "shortlisted", "accepted"]),
                name="unique_active_collaboration_application",
            )
        ]
        indexes = [
            models.Index(fields=["opportunity", "status"]),
            models.Index(fields=["creator", "status"]),
        ]

    def __str__(self):
        return f"{self.creator.display_name} -> {self.opportunity.title} ({self.status})"


class CollaborationInvitation(UUIDTimeStampedModel):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="collaboration_invitations",
    )
    opportunity = models.ForeignKey(
        CollaborationOpportunity,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invitations",
    )
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="collaboration_invitations",
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_collaboration_invitations",
    )
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=InvitationStatusChoices.choices,
        default=InvitationStatusChoices.PENDING,
        db_index=True,
    )
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["creator", "status"]),
            models.Index(fields=["business", "status"]),
        ]


class CollaborationActivity(UUIDTimeStampedModel):
    opportunity = models.ForeignKey(
        CollaborationOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    application = models.ForeignKey(
        CollaborationApplication,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="collaboration_activities",
    )
    action = models.CharField(max_length=60)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Collaboration activities"

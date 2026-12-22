from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.businesses.models import Business
from apps.common.models import UUIDTimeStampedModel
from apps.community.models import Post
from apps.creators.models import CreatorProfile
from apps.events.models import Event
from apps.places.models import Place
from apps.plans.models import Plan


class SavedItemTypeChoices(models.TextChoices):
    PLACE = "place", "Place"
    BUSINESS = "business", "Business"
    CREATOR = "creator", "Creator"
    EVENT = "event", "Event"
    POST = "post", "Post"
    PLAN = "plan", "Plan"


class SavedItem(UUIDTimeStampedModel):
    """
    Unified saved-items bookmark model using explicit nullable foreign keys
    to enforce database referential integrity and avoid generic-FK N+1 queries.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_items",
    )
    item_type = models.CharField(
        max_length=20,
        choices=SavedItemTypeChoices.choices,
        db_index=True,
    )
    place = models.ForeignKey(
        Place, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )
    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )
    creator = models.ForeignKey(
        CreatorProfile, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )
    plan = models.ForeignKey(
        Plan, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_by"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "place"],
                condition=Q(place__isnull=False),
                name="unique_saved_place",
            ),
            models.UniqueConstraint(
                fields=["user", "business"],
                condition=Q(business__isnull=False),
                name="unique_saved_business",
            ),
            models.UniqueConstraint(
                fields=["user", "creator"],
                condition=Q(creator__isnull=False),
                name="unique_saved_creator",
            ),
            models.UniqueConstraint(
                fields=["user", "post"],
                condition=Q(post__isnull=False),
                name="unique_saved_post",
            ),
            models.UniqueConstraint(
                fields=["user", "event"],
                condition=Q(event__isnull=False),
                name="unique_saved_event",
            ),
            models.UniqueConstraint(
                fields=["user", "plan"],
                condition=Q(plan__isnull=False),
                name="unique_saved_plan",
            ),
        ]
        indexes = [models.Index(fields=["user", "item_type", "created_at"])]

    def __str__(self):
        return f"{self.user} saved {self.item_type}"

from django.conf import settings
from django.db import models

from apps.cities.models import City
from apps.common.models import UUIDTimeStampedModel


class Poll(UUIDTimeStampedModel):
    """
    City-based Daily Vibe poll with configurable options and expiration.
    """

    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="polls")
    question = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_polls",
    )

    class Meta:
        ordering = ["-starts_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__gt=models.F("starts_at")),
                name="valid_poll_dates",
            )
        ]
        indexes = [models.Index(fields=["city", "is_active", "expires_at"])]

    def __str__(self):
        return f"{self.city.name}: {self.question}"


class PollOption(UUIDTimeStampedModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=200)
    display_order = models.PositiveSmallIntegerField(default=0)
    vote_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]
        constraints = [
            models.UniqueConstraint(fields=["poll", "text"], name="unique_poll_option_text")
        ]

    def __str__(self):
        return f"{self.text} ({self.vote_count})"


class PollVote(UUIDTimeStampedModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="poll_votes",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["poll", "user"], name="unique_user_vote_per_poll")
        ]
        indexes = [models.Index(fields=["poll", "option"])]

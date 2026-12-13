from django.conf import settings
from django.db import models

from apps.cities.models import City
from apps.common.models import UUIDTimeStampedModel


class RecentSearch(UUIDTimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recent_searches",
    )
    query = models.CharField(max_length=200)
    city = models.ForeignKey(
        City,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recent_searches",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"{self.user}: {self.query}"


class SearchSuggestion(UUIDTimeStampedModel):
    query = models.CharField(max_length=200)
    city = models.ForeignKey(
        City,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="search_suggestions",
    )
    category_type = models.CharField(max_length=30, blank=True)
    popularity_score = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-popularity_score", "query"]
        indexes = [models.Index(fields=["city", "is_active", "popularity_score"])]

    def __str__(self):
        return self.query

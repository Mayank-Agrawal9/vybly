from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import UUIDTimeStampedModel


class Country(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=2, unique=True, help_text="ISO 3166-1 alpha-2 code")
    phone_code = models.CharField(max_length=10, blank=True)
    flag_emoji = models.CharField(max_length=10, blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Countries"

    def __str__(self):
        return self.name


class State(UUIDTimeStampedModel):
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="states")
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["country", "name"], name="unique_state_per_country")
        ]

    def __str__(self):
        return f"{self.name}, {self.country.code}"


class CityCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "City categories"

    def __str__(self):
        return self.name


class City(UUIDTimeStampedModel):
    """
    Central geographic context for discovery, content, businesses, events, and plans.
    """

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=150, unique=True)
    state = models.ForeignKey(State, on_delete=models.PROTECT, related_name="cities")
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="cities")
    category = models.ForeignKey(
        CityCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cities",
    )
    timezone = models.CharField(max_length=50, default="Asia/Kolkata")
    description = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to="cities/covers/", null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-is_featured", "display_order", "name"]
        verbose_name_plural = "Cities"
        constraints = [
            models.UniqueConstraint(fields=["state", "name"], name="unique_city_per_state"),
        ]
        indexes = [
            models.Index(fields=["is_active", "is_featured", "display_order"]),
            models.Index(fields=["country", "state"]),
        ]

    def __str__(self):
        return f"{self.name}, {self.state.name}"


class CityArea(UUIDTimeStampedModel):
    """
    Known neighborhoods / localities within a city for filtering and discovery.
    """

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="areas")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["city", "slug"], name="unique_area_slug_per_city"),
        ]

    def __str__(self):
        return f"{self.name} ({self.city.name})"


class UserSelectedCity(UUIDTimeStampedModel):
    """
    Manual city selection history and current city pointer for a user.
    Does not use GPS or background location tracking.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="selected_cities",
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="selected_by_users")
    is_current = models.BooleanField(default=True, db_index=True)
    selected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-selected_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(is_current=True),
                name="unique_current_city_per_user",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_current"]),
            models.Index(fields=["city", "is_current"]),
        ]

    def __str__(self):
        return f"{self.user} -> {self.city.name} (current={self.is_current})"

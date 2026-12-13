from django.conf import settings
from django.db import models

from apps.cities.models import City
from apps.common.models import PublicationStatusChoices, UUIDTimeStampedModel
from apps.common.validators import validate_image_file


class PlaceCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    image = models.ImageField(
        upload_to="places/categories/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Place categories"

    def __str__(self):
        return self.name


class Place(UUIDTimeStampedModel):
    """
    Physical destination, landmark, venue, or hangout area.
    Strictly separate from Business entities.
    """

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        PlaceCategory,
        on_delete=models.PROTECT,
        related_name="places",
    )
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="places",
    )
    area = models.CharField(max_length=120, blank=True, db_index=True)
    address = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    cover_image = models.ImageField(
        upload_to="places/covers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatusChoices.choices,
        default=PublicationStatusChoices.DRAFT,
        db_index=True,
    )
    is_trending = models.BooleanField(default=False, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_places",
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-is_featured", "-is_trending", "name"]
        indexes = [
            models.Index(fields=["city", "publication_status"]),
            models.Index(fields=["category", "publication_status"]),
            models.Index(fields=["city", "area", "publication_status"]),
            models.Index(fields=["is_trending", "publication_status"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.city.name})"


class PlaceImage(UUIDTimeStampedModel):
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="places/gallery/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]

    def __str__(self):
        return f"Image({self.place.name})"


class PlaceOpeningHour(UUIDTimeStampedModel):
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="opening_hours")
    day_of_week = models.PositiveSmallIntegerField(help_text="0=Monday .. 6=Sunday")
    open_time = models.TimeField(null=True, blank=True)
    close_time = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["day_of_week"]
        constraints = [
            models.UniqueConstraint(
                fields=["place", "day_of_week"],
                name="unique_place_opening_day",
            ),
            models.CheckConstraint(
                condition=models.Q(day_of_week__gte=0, day_of_week__lte=6),
                name="valid_place_day_of_week",
            ),
        ]

    def __str__(self):
        return f"{self.place.name} - Day {self.day_of_week}"


class PlaceBusinessRelation(UUIDTimeStampedModel):
    class RelationType(models.TextChoices):
        LOCATED_AT = "located_at", "Located At"
        NEARBY = "nearby", "Nearby"
        PARTNER = "partner", "Partner"

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="business_relations")
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="place_relations",
    )
    relation_type = models.CharField(
        max_length=20,
        choices=RelationType.choices,
        default=RelationType.LOCATED_AT,
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["place", "business"],
                name="unique_place_business_relation",
            )
        ]

    def __str__(self):
        return f"{self.place.name} <-> {self.business.name}"

from django.conf import settings
from django.db import models

from apps.businesses.models import Business
from apps.cities.models import City
from apps.common.models import PublicationStatusChoices, UUIDTimeStampedModel
from apps.common.validators import validate_image_file
from apps.places.models import Place


class EventCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Event categories"

    def __str__(self):
        return self.name


class Event(UUIDTimeStampedModel):
    """
    Organized public or ticketed activity. Strictly separate from user-created Plans.
    """

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField()
    category = models.ForeignKey(
        EventCategory,
        on_delete=models.PROTECT,
        related_name="events",
    )
    image = models.ImageField(
        upload_to="events/covers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="events")
    venue = models.CharField(max_length=200)
    place = models.ForeignKey(
        Place,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_events",
    )
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField()
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatusChoices.choices,
        default=PublicationStatusChoices.PUBLISHED,
        db_index=True,
    )

    class Meta:
        ordering = ["start_datetime"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_datetime__gt=models.F("start_datetime")),
                name="valid_event_datetimes",
            )
        ]
        indexes = [
            models.Index(fields=["city", "publication_status", "start_datetime"]),
            models.Index(fields=["category", "publication_status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.city.name})"


class EventImage(UUIDTimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="events/gallery/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]


class EventOrganizer(UUIDTimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="organizers")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organized_events",
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organized_events",
    )
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=80, default="Organizer")


class RSVPStatusChoices(models.TextChoices):
    GOING = "going", "Going"
    INTERESTED = "interested", "Interested"
    CANCELLED = "cancelled", "Cancelled"


class EventRSVP(UUIDTimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_rsvps",
    )
    status = models.CharField(
        max_length=20,
        choices=RSVPStatusChoices.choices,
        default=RSVPStatusChoices.GOING,
        db_index=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="unique_event_user_rsvp")
        ]
        indexes = [models.Index(fields=["event", "status"])]

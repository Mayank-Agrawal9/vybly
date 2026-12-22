import re
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.cities.models import City
from apps.common.models import SocialPlatform, UUIDTimeStampedModel
from apps.common.validators import validate_http_url, validate_image_file


USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.]{3,30}$")


def validate_username_format(value):
    if value is None:
        return
    if not USERNAME_REGEX.match(value):
        raise ValidationError(
            "Username must be 3-30 characters and contain only letters, numbers, underscores, or dots."
        )
    if value.lower() in {"me", "admin", "root", "system", "support", "shaharvibe"}:
        raise ValidationError("This username is reserved.")


def validate_dob(value):
    if not value:
        return
    today = date.today()
    if value > today:
        raise ValidationError("Date of birth cannot be in the future.")
    age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
    if age < 13:
        raise ValidationError("Users must be at least 13 years old.")


class ProfileVisibilityChoices(models.TextChoices):
    PUBLIC = "public", "Public"
    CONNECTIONS_ONLY = "connections_only", "Connections Only"
    PRIVATE = "private", "Private"


class MessagePrivacyChoices(models.TextChoices):
    EVERYONE = "everyone", "Everyone"
    CONNECTIONS = "connections", "Connections Only"
    NONE = "none", "No One"


class InterestTag(UUIDTimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        indexes = [models.Index(fields=["is_active", "display_order"])]

    def __str__(self):
        return self.name


class PersonalProfile(UUIDTimeStampedModel):
    """
    Personal profile attached to every single-identity User account.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="personal_profile",
    )
    full_name = models.CharField(max_length=150, blank=True)
    username = models.CharField(
        max_length=30,
        null=True,
        blank=True,
        validators=[validate_username_format],
        db_index=True,
    )
    profile_photo = models.ImageField(
        upload_to="profiles/photos/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    cover_image = models.ImageField(
        upload_to="profiles/covers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    bio = models.TextField(max_length=500, blank=True)
    date_of_birth = models.DateField(null=True, blank=True, validators=[validate_dob])
    selected_city = models.ForeignKey(
        City,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resident_profiles",
    )
    area = models.CharField(max_length=120, blank=True, db_index=True)
    interests = models.ManyToManyField(InterestTag, blank=True, related_name="profiles")
    favourite_places = models.ManyToManyField(
        "places.Place",
        blank=True,
        related_name="favourited_by_profiles",
    )

    # Privacy & public activity settings
    profile_visibility = models.CharField(
        max_length=20,
        choices=ProfileVisibilityChoices.choices,
        default=ProfileVisibilityChoices.PUBLIC,
        db_index=True,
    )
    show_activity_publicly = models.BooleanField(default=True)
    show_city_publicly = models.BooleanField(default=True)
    show_interests_publicly = models.BooleanField(default=True)
    show_social_links_publicly = models.BooleanField(default=True)
    allow_connection_requests = models.BooleanField(default=True)
    allow_messages_from = models.CharField(
        max_length=20,
        choices=MessagePrivacyChoices.choices,
        default=MessagePrivacyChoices.EVERYONE,
    )
    is_onboarding_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                Lower("username"),
                condition=Q(username__isnull=False),
                name="unique_case_insensitive_username",
            ),
        ]
        indexes = [
            models.Index(fields=["selected_city", "profile_visibility"]),
            models.Index(fields=["area"]),
        ]

    def __str__(self):
        return self.username or self.full_name or str(self.user)


class UserSocialLink(UUIDTimeStampedModel):
    profile = models.ForeignKey(
        PersonalProfile,
        on_delete=models.CASCADE,
        related_name="social_links",
    )
    platform = models.ForeignKey(
        SocialPlatform,
        on_delete=models.PROTECT,
        related_name="user_social_links",
    )
    url = models.URLField(max_length=500, validators=[validate_http_url])
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "platform"],
                name="unique_profile_social_platform",
            )
        ]

    def __str__(self):
        return f"{self.profile} - {self.platform.name}"

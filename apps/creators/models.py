from django.conf import settings
from django.db import models

from apps.cities.models import City
from apps.common.models import PublicationStatusChoices, SocialPlatform, UUIDTimeStampedModel
from apps.common.validators import validate_http_url, validate_image_file


class CreatorCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Creator categories"

    def __str__(self):
        return self.name


class CreatorProfile(UUIDTimeStampedModel):
    """
    Creator persona attached to a single-identity User account.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="creator_profile",
    )
    display_name = models.CharField(max_length=150)
    bio = models.TextField(max_length=1000, blank=True)
    profile_image = models.ImageField(
        upload_to="creators/profiles/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    cover_image = models.ImageField(
        upload_to="creators/covers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="creators",
    )
    categories = models.ManyToManyField(
        CreatorCategory,
        through="CreatorCategoryRelation",
        related_name="creators",
        blank=True,
    )
    collaboration_interests = models.TextField(blank=True)
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatusChoices.choices,
        default=PublicationStatusChoices.PUBLISHED,
        db_index=True,
    )
    is_featured = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-is_featured", "-created_at"]
        indexes = [
            models.Index(fields=["city", "publication_status"]),
            models.Index(fields=["is_featured", "publication_status"]),
        ]

    def __str__(self):
        return self.display_name


class CreatorCategoryRelation(UUIDTimeStampedModel):
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="category_relations",
    )
    category = models.ForeignKey(
        CreatorCategory,
        on_delete=models.PROTECT,
        related_name="creator_relations",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "category"],
                name="unique_creator_category_relation",
            )
        ]


class CreatorPortfolio(UUIDTimeStampedModel):
    class MediaTypeChoices(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO_LINK = "video_link", "Video Link"
        ARTICLE = "article", "Article"

    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="portfolio_items",
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    media_type = models.CharField(
        max_length=20,
        choices=MediaTypeChoices.choices,
        default=MediaTypeChoices.IMAGE,
    )
    media_file = models.ImageField(
        upload_to="creators/portfolio/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    external_url = models.URLField(max_length=500, blank=True, validators=[validate_http_url])
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]


class CreatorSocialLink(UUIDTimeStampedModel):
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="social_links",
    )
    platform = models.ForeignKey(
        SocialPlatform,
        on_delete=models.PROTECT,
        related_name="creator_social_links",
    )
    url = models.URLField(max_length=500, validators=[validate_http_url])
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "platform"],
                name="unique_creator_social_platform",
            )
        ]


class CreatorAvailability(UUIDTimeStampedModel):
    creator = models.OneToOneField(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="availability",
    )
    is_available_for_collaborations = models.BooleanField(default=True, db_index=True)
    preferred_compensation = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    next_available_from = models.DateField(null=True, blank=True)


class CreatorProfileView(UUIDTimeStampedModel):
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="profile_views",
    )
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="viewed_creators",
    )

    class Meta:
        indexes = [models.Index(fields=["creator", "created_at"])]

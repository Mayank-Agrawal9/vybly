from django.conf import settings
from django.db import models

from apps.cities.models import City
from apps.common.models import PublicationStatusChoices, SocialPlatform, UUIDTimeStampedModel
from apps.common.validators import validate_http_url, validate_image_file


class BusinessCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Business categories"

    def __str__(self):
        return self.name


class Business(UUIDTimeStampedModel):
    """
    Self-service local business page. Distinct from physical Place records.
    """

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    logo = models.ImageField(
        upload_to="businesses/logos/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    cover_image = models.ImageField(
        upload_to="businesses/covers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        BusinessCategory,
        on_delete=models.PROTECT,
        related_name="businesses",
    )
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="businesses",
    )
    area = models.CharField(max_length=120, blank=True, db_index=True)
    full_address = models.TextField(blank=True)
    contact_number = models.CharField(max_length=25, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True, validators=[validate_http_url])
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatusChoices.choices,
        default=PublicationStatusChoices.DRAFT,
        db_index=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_businesses",
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Businesses"
        indexes = [
            models.Index(fields=["city", "publication_status"]),
            models.Index(fields=["category", "publication_status"]),
            models.Index(fields=["city", "area", "publication_status"]),
            models.Index(fields=["owner", "publication_status"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.city.name})"


class BusinessImage(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="businesses/gallery/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]


class BusinessOpeningHour(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="opening_hours")
    day_of_week = models.PositiveSmallIntegerField(help_text="0=Monday .. 6=Sunday")
    open_time = models.TimeField(null=True, blank=True)
    close_time = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["day_of_week"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "day_of_week"],
                name="unique_business_opening_day",
            ),
            models.CheckConstraint(
                condition=models.Q(day_of_week__gte=0, day_of_week__lte=6),
                name="valid_business_day_of_week",
            ),
        ]


class BusinessSocialLink(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="social_links")
    platform = models.ForeignKey(
        SocialPlatform,
        on_delete=models.PROTECT,
        related_name="business_social_links",
    )
    url = models.URLField(max_length=500, validators=[validate_http_url])
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "platform"],
                name="unique_business_social_platform",
            )
        ]


class BusinessMemberRoleChoices(models.TextChoices):
    OWNER = "owner", "Owner"
    ADMIN = "admin", "Admin"
    EDITOR = "editor", "Editor"


class BusinessMember(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="business_memberships",
    )
    role = models.CharField(
        max_length=20,
        choices=BusinessMemberRoleChoices.choices,
        default=BusinessMemberRoleChoices.EDITOR,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "user"], name="unique_business_member"),
        ]
        indexes = [
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["business", "role", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user} -> {self.business.name} ({self.role})"


class BusinessFollow(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="followers")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followed_businesses",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "user"], name="unique_business_follow"),
        ]
        indexes = [models.Index(fields=["business", "created_at"])]


class BusinessEnquiryStatusChoices(models.TextChoices):
    NEW = "new", "New"
    IN_PROGRESS = "in_progress", "In Progress"
    REPLIED = "replied", "Replied"
    CLOSED = "closed", "Closed"


class BusinessEnquiry(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="enquiries")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_business_enquiries",
    )
    subject = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=BusinessEnquiryStatusChoices.choices,
        default=BusinessEnquiryStatusChoices.NEW,
        db_index=True,
    )
    reply_note = models.TextField(blank=True)
    replied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replied_business_enquiries",
    )
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Business enquiries"
        indexes = [models.Index(fields=["business", "status", "created_at"])]


class BusinessPost(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="posts")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="authored_business_posts",
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(
        upload_to="businesses/posts/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    is_promotional = models.BooleanField(default=True)
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatusChoices.choices,
        default=PublicationStatusChoices.PUBLISHED,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["business", "publication_status", "created_at"])]


class BusinessOffer(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="offers")
    title = models.CharField(max_length=180)
    description = models.TextField()
    offer_code = models.CharField(max_length=50, blank=True)
    discount_text = models.CharField(max_length=100, blank=True)
    terms = models.TextField(blank=True)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valid_until__gt=models.F("valid_from")),
                name="valid_business_offer_dates",
            )
        ]
        indexes = [models.Index(fields=["business", "is_active", "valid_until"])]


class BusinessPageSettings(UUIDTimeStampedModel):
    business = models.OneToOneField(
        Business,
        on_delete=models.CASCADE,
        related_name="page_settings",
    )
    allow_enquiries = models.BooleanField(default=True)
    show_contact_number = models.BooleanField(default=True)
    show_email = models.BooleanField(default=True)
    auto_reply_message = models.TextField(blank=True)


class BusinessPageView(UUIDTimeStampedModel):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="page_views")
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="viewed_businesses",
    )

    class Meta:
        indexes = [models.Index(fields=["business", "created_at"])]

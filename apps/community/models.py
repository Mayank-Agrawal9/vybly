from django.conf import settings
from django.db import models

from apps.businesses.models import Business
from apps.cities.models import City
from apps.common.models import UUIDTimeStampedModel
from apps.common.validators import validate_image_file


class PostTypeChoices(models.TextChoices):
    PERSONAL = "personal", "Personal Post"
    CREATOR = "creator", "Creator Post"
    BUSINESS_ANNOUNCEMENT = "business_announcement", "Business Announcement"
    CITY_NEWS = "city_news", "Editorial City News"
    COMMUNITY = "community", "Community Post"


class PostModerationStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    PUBLISHED = "published", "Published"
    REJECTED = "rejected", "Rejected"
    REMOVED = "removed", "Removed"


class PostCategory(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Post categories"

    def __str__(self):
        return self.name


class Post(UUIDTimeStampedModel):
    """
    Community content, personal/creator posts, business announcements, and editorial city news.
    """

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_posts",
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="posts")
    category = models.ForeignKey(
        PostCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="community_posts",
    )
    post_type = models.CharField(
        max_length=30,
        choices=PostTypeChoices.choices,
        default=PostTypeChoices.COMMUNITY,
        db_index=True,
    )
    title = models.CharField(max_length=200, blank=True)
    content = models.TextField()
    is_promotional = models.BooleanField(default=False, db_index=True)
    moderation_status = models.CharField(
        max_length=20,
        choices=PostModerationStatusChoices.choices,
        default=PostModerationStatusChoices.PUBLISHED,
        db_index=True,
    )
    likes_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    shares_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["city", "post_type", "moderation_status"]),
            models.Index(fields=["author", "moderation_status"]),
        ]

    def __str__(self):
        return f"{self.post_type}: {self.title or self.content[:40]}"


class PostImage(UUIDTimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="community/posts/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]


class PostLike(UUIDTimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_likes",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="unique_post_like"),
        ]


class PostComment(UUIDTimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_comments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
    )
    content = models.TextField(max_length=2000)
    is_removed = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["post", "is_removed", "created_at"])]


class PostShare(UUIDTimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="shares")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_shares",
    )
    caption = models.CharField(max_length=300, blank=True)

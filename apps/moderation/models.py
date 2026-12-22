from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.businesses.models import Business
from apps.common.models import UUIDTimeStampedModel
from apps.community.models import Post
from apps.creators.models import CreatorProfile
from apps.events.models import Event
from apps.plans.models import Plan
from apps.reports.models import ContentReport


class UserBlock(UUIDTimeStampedModel):
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocking_relations",
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocked_by_relations",
    )
    reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="unique_user_block"),
            models.CheckConstraint(condition=~Q(blocker=F("blocked")), name="prevent_self_block"),
        ]
        indexes = [
            models.Index(fields=["blocker", "blocked"]),
            models.Index(fields=["blocked", "blocker"]),
        ]


class UserMute(UUIDTimeStampedModel):
    muter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="muting_relations",
    )
    muted = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="muted_by_relations",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["muter", "muted"], name="unique_user_mute"),
            models.CheckConstraint(condition=~Q(muter=F("muted")), name="prevent_self_mute"),
        ]


class ModerationActionTypeChoices(models.TextChoices):
    REMOVE_POST = "remove_post", "Remove Post"
    REJECT_POST = "reject_post", "Reject Post"
    SUSPEND_USER = "suspend_user", "Suspend User"
    UNSUSPEND_USER = "unsuspend_user", "Unsuspend User"
    UNPUBLISH_BUSINESS = "unpublish_business", "Unpublish Business"
    UNPUBLISH_CREATOR = "unpublish_creator", "Unpublish Creator"
    CANCEL_EVENT = "cancel_event", "Cancel Event"
    CANCEL_PLAN = "cancel_plan", "Cancel Plan"
    DISMISS_REPORT = "dismiss_report", "Dismiss Report"


class ModerationAction(UUIDTimeStampedModel):
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="moderation_actions",
    )
    report = models.ForeignKey(
        ContentReport,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_actions",
    )
    action_type = models.CharField(
        max_length=30,
        choices=ModerationActionTypeChoices.choices,
        db_index=True,
    )
    reason = models.TextField(blank=True)
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_actions_received",
    )
    target_post = models.ForeignKey(
        Post, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderation_actions"
    )
    target_business = models.ForeignKey(
        Business, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderation_actions"
    )
    target_creator = models.ForeignKey(
        CreatorProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderation_actions"
    )
    target_event = models.ForeignKey(
        Event, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderation_actions"
    )
    target_plan = models.ForeignKey(
        Plan, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderation_actions"
    )

    class Meta:
        ordering = ["-created_at"]


class ContentVisibilitySettings(UUIDTimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="content_visibility_settings",
    )
    hide_promotional_posts = models.BooleanField(default=False)
    hide_muted_users_posts = models.BooleanField(default=True)
    restricted_keywords = models.JSONField(default=list, blank=True)


class CommunityGuidelines(UUIDTimeStampedModel):
    version = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_active = models.BooleanField(default=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Community guidelines"

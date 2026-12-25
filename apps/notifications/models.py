from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimeStampedModel


class NotificationCategoryChoices(models.TextChoices):
    FOLLOW = "follow", "Follow"
    CONNECTION_REQUEST = "connection_request", "Connection Request"
    CONNECTION_ACCEPTED = "connection_accepted", "Connection Accepted"
    MESSAGE = "message", "Message"
    BUSINESS_ENQUIRY = "business_enquiry", "Business Enquiry"
    COLLABORATION_INVITATION = "collaboration_invitation", "Collaboration Invitation"
    COLLABORATION_APPLICATION = "collaboration_application", "Collaboration Application"
    EVENT_UPDATE = "event_update", "Event Update"
    PLAN_JOIN_REQUEST = "plan_join_request", "Plan Join Request"
    CITY_ACTIVITY = "city_activity", "City Activity"


class Notification(UUIDTimeStampedModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="triggered_notifications",
    )
    category = models.CharField(
        max_length=40,
        choices=NotificationCategoryChoices.choices,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    reference_type = models.CharField(max_length=50, blank=True)
    reference_id = models.UUIDField(null=True, blank=True)
    deep_link = models.CharField(max_length=255, blank=True)
    group_key = models.CharField(max_length=120, blank=True, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
            models.Index(fields=["recipient", "category", "created_at"]),
        ]

    def __str__(self):
        return f"Notif({self.recipient} - {self.category})"


class NotificationPreference(UUIDTimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    in_app_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=False)
    muted_categories = models.JSONField(default=list, blank=True)


class NotificationDevice(UUIDTimeStampedModel):
    class PlatformChoices(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"
        WEB = "web", "Web"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_devices",
    )
    device_token = models.CharField(max_length=500, unique=True)
    platform = models.CharField(max_length=20, choices=PlatformChoices.choices)
    device_name = models.CharField(max_length=120, blank=True)
    app_version = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen_at"]
        indexes = [models.Index(fields=["user", "is_active"])]

    def __str__(self):
        return f"{self.platform}:{self.device_token[:16]}"

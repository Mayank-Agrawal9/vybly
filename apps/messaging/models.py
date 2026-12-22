from django.conf import settings
from django.db import models

from apps.businesses.models import Business
from apps.collaborations.models import CollaborationOpportunity
from apps.common.models import UUIDTimeStampedModel
from apps.common.validators import validate_attachment_file, validate_image_file
from apps.events.models import Event
from apps.plans.models import Plan


class ConversationTypeChoices(models.TextChoices):
    PERSONAL = "personal", "Personal"
    GROUP = "group", "Group Chat"
    BUSINESS_ENQUIRY = "business_enquiry", "Business Enquiry"
    CREATOR_COLLABORATION = "creator_collaboration", "Creator Collaboration"
    EVENT_COORDINATION = "event_coordination", "Event Coordination"
    PLAN_COORDINATION = "plan_coordination", "Plan Coordination"


class ParticipantRoleChoices(models.TextChoices):
    ADMIN = "admin", "Admin"
    MEMBER = "member", "Member"


class MessageTypeChoices(models.TextChoices):
    TEXT = "text", "Text"
    IMAGE = "image", "Image"
    VIDEO = "video", "Video"
    AUDIO = "audio", "Audio"
    FILE = "file", "File"
    SYSTEM = "system", "System"


class Conversation(UUIDTimeStampedModel):
    """
    Unified messaging conversation supporting 1-on-1 DMs, context chats, and
    full WhatsApp/Instagram-style group chats.
    """

    conversation_type = models.CharField(
        max_length=30,
        choices=ConversationTypeChoices.choices,
        default=ConversationTypeChoices.PERSONAL,
        db_index=True,
    )
    is_group = models.BooleanField(default=False, db_index=True)
    title = models.CharField(max_length=200, blank=True)
    description = models.TextField(max_length=1000, blank=True)
    avatar = models.ImageField(
        upload_to="messaging/groups/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    only_admins_can_send = models.BooleanField(default=False)
    only_admins_can_edit_info = models.BooleanField(default=True)
    invite_link_token = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_conversations",
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    opportunity = models.ForeignKey(
        CollaborationOpportunity,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    plan = models.ForeignKey(
        Plan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]
        indexes = [
            models.Index(fields=["conversation_type", "last_message_at"]),
            models.Index(fields=["is_group", "last_message_at"]),
        ]

    def __str__(self):
        return self.title or f"{self.conversation_type} ({self.id})"


class ConversationParticipant(UUIDTimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="participants"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_participations",
    )
    role = models.CharField(
        max_length=20,
        choices=ParticipantRoleChoices.choices,
        default=ParticipantRoleChoices.MEMBER,
    )
    is_active = models.BooleanField(default=True)
    is_pinned = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    cleared_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="unique_conversation_participant",
            )
        ]
        indexes = [
            models.Index(fields=["user", "is_active", "is_archived", "is_pinned"]),
            models.Index(fields=["conversation", "role", "is_active"]),
        ]


class Message(UUIDTimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    message_type = models.CharField(
        max_length=20,
        choices=MessageTypeChoices.choices,
        default=MessageTypeChoices.TEXT,
        db_index=True,
    )
    body = models.TextField(blank=True)
    reply_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies",
    )
    forwarded_from = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forwards",
    )
    is_forwarded = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted_for_everyone = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "created_at"])]


class MessageAttachment(UUIDTimeStampedModel):
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(
        upload_to="messaging/attachments/",
        validators=[validate_attachment_file],
    )
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0)


class MessageReadStatus(UUIDTimeStampedModel):
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="read_statuses"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_read_statuses",
    )
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["message", "user"],
                name="unique_message_read_status",
            )
        ]


class MessageReaction(UUIDTimeStampedModel):
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="reactions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_reactions",
    )
    emoji = models.CharField(max_length=32)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["message", "user", "emoji"],
                name="unique_message_user_emoji_reaction",
            )
        ]
        indexes = [models.Index(fields=["message", "emoji"])]


class MessageDeletion(UUIDTimeStampedModel):
    """
    Per-user 'Delete for me' marker so the message stays visible for other participants.
    """

    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="user_deletions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="deleted_messages",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["message", "user"],
                name="unique_message_user_deletion",
            )
        ]


class PinnedMessage(UUIDTimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="pinned_messages"
    )
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="pins"
    )
    pinned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="pinned_messages",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "message"],
                name="unique_pinned_message_per_conversation",
            )
        ]


class StarredMessage(UUIDTimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="starred_messages",
    )
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="starred_by"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "message"],
                name="unique_starred_message_per_user",
            )
        ]


class ConversationMute(UUIDTimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="mutes"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="muted_conversations",
    )
    is_muted = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="unique_conversation_mute",
            )
        ]

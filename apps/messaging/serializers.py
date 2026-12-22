from collections import defaultdict

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.businesses.models import Business
from apps.collaborations.models import CollaborationOpportunity
from apps.common.validators import validate_attachment_file, validate_image_file
from apps.events.models import Event
from apps.messaging.models import (
    Conversation,
    ConversationTypeChoices,
    Message,
    MessageAttachment,
    MessageReadStatus,
    MessageTypeChoices,
    ParticipantRoleChoices,
    PinnedMessage,
    StarredMessage,
)
from apps.plans.models import Plan

User = get_user_model()


class ConversationParticipantDetailSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(source="user.id")
    username = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    role = serializers.CharField()

    def get_username(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.username if p else None

    def get_full_name(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.full_name if p else ""


class MessageAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageAttachment
        fields = ["id", "file", "file_name", "file_size"]


class MessageReplyPreviewSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_username = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "sender_id", "sender_username", "message_type", "body", "is_deleted_for_everyone"]

    def get_sender_username(self, obj):
        p = getattr(obj.sender, "personal_profile", None)
        return p.username if p else None


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_username = serializers.SerializerMethodField()
    attachments = MessageAttachmentSerializer(many=True, read_only=True)
    reply_to_detail = MessageReplyPreviewSerializer(source="reply_to", read_only=True)
    reactions = serializers.SerializerMethodField()
    is_read_by_me = serializers.SerializerMethodField()
    read_by_count = serializers.SerializerMethodField()
    is_starred = serializers.SerializerMethodField()
    is_pinned = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation",
            "sender_id",
            "sender_username",
            "message_type",
            "body",
            "reply_to",
            "reply_to_detail",
            "forwarded_from",
            "is_forwarded",
            "is_edited",
            "edited_at",
            "is_deleted_for_everyone",
            "deleted_at",
            "attachments",
            "reactions",
            "is_read_by_me",
            "read_by_count",
            "is_starred",
            "is_pinned",
            "created_at",
        ]

    def get_sender_username(self, obj):
        p = getattr(obj.sender, "personal_profile", None)
        return p.username if p else None

    def get_reactions(self, obj):
        request = self.context.get("request")
        current_user_id = request.user.id if (request and request.user.is_authenticated) else None
        counts = defaultdict(int)
        user_reacted = set()
        for r in obj.reactions.all():
            counts[r.emoji] += 1
            if current_user_id and r.user_id == current_user_id:
                user_reacted.add(r.emoji)
        return [
            {
                "emoji": emoji,
                "count": count,
                "reacted_by_me": emoji in user_reacted,
            }
            for emoji, count in counts.items()
        ]

    def get_is_read_by_me(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if obj.sender_id == request.user.id:
            return True
        return any(rs.user_id == request.user.id for rs in obj.read_statuses.all())

    def get_read_by_count(self, obj):
        return sum(1 for rs in obj.read_statuses.all() if rs.user_id != obj.sender_id)

    def get_is_starred(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.starred_by.filter(user=request.user).exists()

    def get_is_pinned(self, obj):
        return obj.pins.exists()


class MessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(required=False, allow_blank=True, default="")
    message_type = serializers.ChoiceField(
        choices=[
            (MessageTypeChoices.TEXT, "Text"),
            (MessageTypeChoices.IMAGE, "Image"),
            (MessageTypeChoices.VIDEO, "Video"),
            (MessageTypeChoices.AUDIO, "Audio"),
            (MessageTypeChoices.FILE, "File"),
        ],
        default=MessageTypeChoices.TEXT,
        required=False,
    )
    reply_to = serializers.UUIDField(required=False, allow_null=True)
    attachments = serializers.ListField(
        child=serializers.FileField(validators=[validate_attachment_file]),
        required=False,
        allow_empty=True,
    )


class MessageEditSerializer(serializers.Serializer):
    body = serializers.CharField()


class MessageReactionSerializer(serializers.Serializer):
    emoji = serializers.CharField(max_length=32)


class MessageForwardSerializer(serializers.Serializer):
    conversation_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )


class MessageReadReceiptSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    username = serializers.SerializerMethodField()

    class Meta:
        model = MessageReadStatus
        fields = ["user_id", "username", "read_at"]

    def get_username(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.username if p else None


class PinnedMessageSerializer(serializers.ModelSerializer):
    message = MessageSerializer(read_only=True)
    pinned_by_id = serializers.UUIDField(source="pinned_by.id", read_only=True, default=None)

    class Meta:
        model = PinnedMessage
        fields = ["id", "message", "pinned_by_id", "created_at"]


class StarredMessageSerializer(serializers.ModelSerializer):
    message = MessageSerializer(read_only=True)

    class Meta:
        model = StarredMessage
        fields = ["id", "message", "created_at"]


class ConversationCreateSerializer(serializers.Serializer):
    conversation_type = serializers.ChoiceField(
        choices=ConversationTypeChoices.choices,
        default=ConversationTypeChoices.PERSONAL,
    )
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    participant_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )
    business = serializers.PrimaryKeyRelatedField(
        queryset=Business.objects.all(), required=False, allow_null=True
    )
    opportunity = serializers.PrimaryKeyRelatedField(
        queryset=CollaborationOpportunity.objects.all(), required=False, allow_null=True
    )
    event = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.all(), required=False, allow_null=True
    )
    plan = serializers.PrimaryKeyRelatedField(
        queryset=Plan.objects.all(), required=False, allow_null=True
    )

    def validate_participant_ids(self, value):
        users = list(User.objects.filter(id__in=value, is_active=True, is_suspended=False))
        if len(users) != len(set(value)):
            raise serializers.ValidationError("One or more participant users were not found.")
        return users


class GroupCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    avatar = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_file])
    participant_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )
    only_admins_can_send = serializers.BooleanField(default=False, required=False)
    only_admins_can_edit_info = serializers.BooleanField(default=True, required=False)

    def validate_participant_ids(self, value):
        users = list(User.objects.filter(id__in=value, is_active=True, is_suspended=False))
        if len(users) != len(set(value)):
            raise serializers.ValidationError("One or more participant users were not found.")
        return users


class GroupUpdateSerializer(serializers.ModelSerializer):
    only_admins_can_send = serializers.BooleanField(required=False)
    only_admins_can_edit_info = serializers.BooleanField(required=False)

    class Meta:
        model = Conversation
        fields = [
            "title",
            "description",
            "avatar",
            "only_admins_can_send",
            "only_admins_can_edit_info",
        ]


class GroupAddMembersSerializer(serializers.Serializer):
    participant_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )

    def validate_participant_ids(self, value):
        users = list(User.objects.filter(id__in=value, is_active=True, is_suspended=False))
        if len(users) != len(set(value)):
            raise serializers.ValidationError("One or more participant users were not found.")
        return users


class GroupMemberRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ParticipantRoleChoices.choices)


class ConversationMuteSerializer(serializers.Serializer):
    is_muted = serializers.BooleanField(default=True)


class ConversationPinSerializer(serializers.Serializer):
    is_pinned = serializers.BooleanField(default=True)


class ConversationArchiveSerializer(serializers.Serializer):
    is_archived = serializers.BooleanField(default=True)


class ConversationSerializer(serializers.ModelSerializer):
    participants = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    is_muted = serializers.SerializerMethodField()
    is_pinned = serializers.SerializerMethodField()
    is_archived = serializers.SerializerMethodField()
    pinned_messages_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "conversation_type",
            "is_group",
            "title",
            "description",
            "avatar",
            "only_admins_can_send",
            "only_admins_can_edit_info",
            "business",
            "opportunity",
            "event",
            "plan",
            "participants",
            "unread_count",
            "is_muted",
            "is_pinned",
            "is_archived",
            "pinned_messages_count",
            "last_message",
            "last_message_at",
            "created_at",
        ]

    def _my_participant(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        for p in obj.participants.all():
            if p.user_id == request.user.id and p.is_active:
                return p
        return None

    def get_participants(self, obj):
        active = [p for p in obj.participants.all() if p.is_active]
        return ConversationParticipantDetailSerializer(active, many=True).data

    def get_unread_count(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return 0
        qs = Message.objects.filter(conversation=obj).exclude(sender=request.user).exclude(
            read_statuses__user=request.user
        )
        me = self._my_participant(obj)
        if me and me.cleared_at:
            qs = qs.filter(created_at__gt=me.cleared_at)
        return qs.count()

    def get_is_muted(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        mute = obj.mutes.filter(user=request.user).first()
        return mute.is_muted if mute else False

    def get_is_pinned(self, obj):
        me = self._my_participant(obj)
        return me.is_pinned if me else False

    def get_is_archived(self, obj):
        me = self._my_participant(obj)
        return me.is_archived if me else False

    def get_pinned_messages_count(self, obj):
        return obj.pinned_messages.count()

    def get_last_message(self, obj):
        request = self.context.get("request")
        qs = obj.messages.all()
        me = self._my_participant(obj)
        if me and me.cleared_at:
            qs = qs.filter(created_at__gt=me.cleared_at)
        if request and request.user.is_authenticated:
            qs = qs.exclude(user_deletions__user=request.user)
        last = qs.order_by("-created_at").first()
        if not last:
            return None
        return {
            "id": str(last.id),
            "sender_id": str(last.sender_id),
            "message_type": last.message_type,
            "body": "" if last.is_deleted_for_everyone else last.body[:120],
            "is_deleted_for_everyone": last.is_deleted_for_everyone,
            "created_at": last.created_at,
        }

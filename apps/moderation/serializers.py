from rest_framework import serializers

from apps.moderation.models import (
    CommunityGuidelines,
    ContentVisibilitySettings,
    ModerationAction,
    ModerationActionTypeChoices,
    UserBlock,
)


class UserBlockSerializer(serializers.ModelSerializer):
    blocked_user_id = serializers.UUIDField(source="blocked.id", read_only=True)
    blocked_username = serializers.SerializerMethodField()

    class Meta:
        model = UserBlock
        fields = ["id", "blocked_user_id", "blocked_username", "reason", "created_at"]

    def get_blocked_username(self, obj):
        p = getattr(obj.blocked, "personal_profile", None)
        return p.username if p else None


class BlockUserInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class ContentVisibilitySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentVisibilitySettings
        fields = ["hide_promotional_posts", "hide_muted_users_posts", "restricted_keywords"]


class CommunityGuidelinesSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunityGuidelines
        fields = ["id", "version", "title", "content", "published_at"]


class AdminModerationReviewSerializer(serializers.Serializer):
    action_type = serializers.ChoiceField(choices=ModerationActionTypeChoices.choices)
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    resolution_note = serializers.CharField(required=False, allow_blank=True, default="")


class ModerationActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModerationAction
        fields = ["id", "action_type", "reason", "report", "created_at"]


class SuspendUserSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")

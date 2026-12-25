from rest_framework import serializers

from apps.notifications.models import (
    Notification,
    NotificationDevice,
    NotificationPreference,
)


class NotificationSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(source="actor.id", read_only=True, default=None)
    actor_username = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "actor_id",
            "actor_username",
            "category",
            "title",
            "body",
            "reference_type",
            "reference_id",
            "deep_link",
            "group_key",
            "is_read",
            "read_at",
            "created_at",
        ]

    def get_actor_username(self, obj):
        if not obj.actor:
            return None
        p = getattr(obj.actor, "personal_profile", None)
        return p.username if p else None


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["in_app_enabled", "push_enabled", "email_enabled", "muted_categories"]


class NotificationDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationDevice
        fields = [
            "id",
            "device_token",
            "platform",
            "device_name",
            "app_version",
            "is_active",
            "last_seen_at",
            "created_at",
        ]
        read_only_fields = ["id", "is_active", "last_seen_at", "created_at"]
        extra_kwargs = {
            "device_token": {"validators": []},  # Handled via update_or_create on re-registration
        }

    def validate_device_token(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Device token cannot be empty.")
        return cleaned


class UnregisterDeviceSerializer(serializers.Serializer):
    device_token = serializers.CharField(max_length=500)


class TestPushSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, default="ShaharVibe Test Push")
    body = serializers.CharField(required=False, default="Firebase push notifications are configured!")


class AdminBroadcastPushSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=120, required=False, allow_blank=True)
    user_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
    )
    title = serializers.CharField(max_length=200)
    body = serializers.CharField(required=False, allow_blank=True, default="")
    deep_link = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if not attrs.get("topic") and not attrs.get("user_ids"):
            raise serializers.ValidationError("Provide either 'topic' or 'user_ids'.")
        return attrs

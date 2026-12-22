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
        fields = ["id", "device_token", "platform", "is_active", "created_at"]
        read_only_fields = ["id", "is_active", "created_at"]

from rest_framework import serializers

from apps.profiles.serializers import PublicPersonalProfileSerializer
from apps.social.models import ConnectionRequest, UserFollow


class SocialUserSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    username = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    profile_photo = serializers.SerializerMethodField()

    def get_username(self, obj):
        p = getattr(obj, "personal_profile", None)
        return p.username if p else None

    def get_full_name(self, obj):
        p = getattr(obj, "personal_profile", None)
        return p.full_name if p else ""

    def get_profile_photo(self, obj):
        p = getattr(obj, "personal_profile", None)
        return p.profile_photo.url if (p and p.profile_photo) else None


class UserFollowSerializer(serializers.ModelSerializer):
    follower = SocialUserSummarySerializer(read_only=True)
    following = SocialUserSummarySerializer(read_only=True)

    class Meta:
        model = UserFollow
        fields = ["id", "follower", "following", "created_at"]


class ConnectionRequestSerializer(serializers.ModelSerializer):
    sender = SocialUserSummarySerializer(read_only=True)
    receiver = SocialUserSummarySerializer(read_only=True)

    class Meta:
        model = ConnectionRequest
        fields = ["id", "sender", "receiver", "status", "responded_at", "created_at"]

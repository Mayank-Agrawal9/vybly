from django.utils import timezone
from rest_framework import serializers

from apps.cities.models import City
from apps.places.models import Place
from apps.plans.models import Plan, PlanJoinRequest, PlanParticipant


class PlanParticipantSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    username = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = PlanParticipant
        fields = ["id", "user_id", "username", "full_name", "role", "created_at"]

    def get_username(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.username if p else None

    def get_full_name(self, obj):
        p = getattr(obj.user, "personal_profile", None)
        return p.full_name if p else ""


class PlanJoinRequestSerializer(serializers.ModelSerializer):
    requester_id = serializers.UUIDField(source="requester.id", read_only=True)
    requester_username = serializers.SerializerMethodField()

    class Meta:
        model = PlanJoinRequest
        fields = ["id", "plan", "requester_id", "requester_username", "message", "status", "reviewed_at", "created_at"]

    def get_requester_username(self, obj):
        p = getattr(obj.requester, "personal_profile", None)
        return p.username if p else None


class PlanListSerializer(serializers.ModelSerializer):
    host_id = serializers.UUIDField(source="host.id", read_only=True)
    host_username = serializers.SerializerMethodField()
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    place_name = serializers.CharField(source="place.name", read_only=True, default=None)
    participants_count = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            "id",
            "host_id",
            "host_username",
            "title",
            "description",
            "place",
            "place_name",
            "city",
            "city_name",
            "city_slug",
            "area",
            "scheduled_at",
            "participant_limit",
            "participants_count",
            "visibility",
            "status",
            "created_at",
        ]

    def get_host_username(self, obj):
        p = getattr(obj.host, "personal_profile", None)
        return p.username if p else None

    def get_participants_count(self, obj):
        return obj.participants.filter(is_active=True).count()


class PlanDetailSerializer(PlanListSerializer):
    participants = serializers.SerializerMethodField()

    class Meta(PlanListSerializer.Meta):
        fields = PlanListSerializer.Meta.fields + ["participants"]

    def get_participants(self, obj):
        active = [p for p in obj.participants.all() if p.is_active]
        return PlanParticipantSerializer(active, many=True).data


class PlanWriteSerializer(serializers.ModelSerializer):
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True), required=False)
    place = serializers.PrimaryKeyRelatedField(
        queryset=Place.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Plan
        fields = [
            "title",
            "description",
            "place",
            "city",
            "area",
            "scheduled_at",
            "participant_limit",
            "visibility",
        ]

    def validate_scheduled_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Plan scheduled_at must be in the future.")
        return value

    def validate_participant_limit(self, value):
        if value < 2:
            raise serializers.ValidationError("Participant limit must be at least 2 (including host).")
        return value


class PlanJoinActionSerializer(serializers.Serializer):
    message = serializers.CharField(required=False, allow_blank=True, default="")


class PlanRequestDecisionSerializer(serializers.Serializer):
    request_id = serializers.UUIDField(required=False)
    user_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if not attrs.get("request_id") and not attrs.get("user_id"):
            raise serializers.ValidationError("Provide either request_id or user_id.")
        return attrs

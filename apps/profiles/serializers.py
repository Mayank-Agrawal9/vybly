from rest_framework import serializers

from apps.cities.models import City
from apps.cities.serializers import CityListSerializer
from apps.common.models import PublicationStatusChoices
from apps.places.models import Place
from apps.profiles.models import InterestTag, PersonalProfile, UserSocialLink


class InterestTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterestTag
        fields = ["id", "name", "slug", "icon"]


class UserSocialLinkSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source="platform.name", read_only=True)
    platform_slug = serializers.CharField(source="platform.slug", read_only=True)

    class Meta:
        model = UserSocialLink
        fields = ["id", "platform", "platform_name", "platform_slug", "url", "display_order"]
        read_only_fields = ["id", "platform_name", "platform_slug"]

    def validate_platform(self, value):
        if not value.is_active:
            raise serializers.ValidationError("This social platform is not active.")
        return value


class PersonalProfileMeSerializer(serializers.ModelSerializer):
    mobile_number = serializers.CharField(source="user.mobile_number", read_only=True)
    active_mode = serializers.CharField(source="user.active_mode", read_only=True)
    selected_city_detail = CityListSerializer(source="selected_city", read_only=True)
    interests_detail = InterestTagSerializer(source="interests", many=True, read_only=True)
    social_links = UserSocialLinkSerializer(many=True, read_only=True)
    selected_city = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    interests = serializers.PrimaryKeyRelatedField(
        queryset=InterestTag.objects.filter(is_active=True),
        many=True,
        required=False,
    )
    favourite_places = serializers.PrimaryKeyRelatedField(
        queryset=Place.objects.filter(publication_status=PublicationStatusChoices.PUBLISHED),
        many=True,
        required=False,
    )

    class Meta:
        model = PersonalProfile
        fields = [
            "id",
            "mobile_number",
            "active_mode",
            "full_name",
            "username",
            "profile_photo",
            "cover_image",
            "bio",
            "date_of_birth",
            "selected_city",
            "selected_city_detail",
            "area",
            "interests",
            "interests_detail",
            "favourite_places",
            "social_links",
            "profile_visibility",
            "show_activity_publicly",
            "show_city_publicly",
            "show_interests_publicly",
            "show_social_links_publicly",
            "allow_connection_requests",
            "allow_messages_from",
            "is_onboarding_completed",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "mobile_number", "active_mode", "created_at", "updated_at"]

    def validate_username(self, value):
        if value is None or value == "":
            return None
        qs = PersonalProfile.objects.filter(username__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This username is already taken.")
        return value


class PublicPersonalProfileSerializer(serializers.ModelSerializer):
    """
    Public representation strictly excludes sensitive personal data such as
    mobile_number, email, date_of_birth, and private preference flags.
    """

    user_id = serializers.UUIDField(source="user.id", read_only=True)
    selected_city = serializers.SerializerMethodField()
    interests = serializers.SerializerMethodField()
    social_links = serializers.SerializerMethodField()

    class Meta:
        model = PersonalProfile
        fields = [
            "id",
            "user_id",
            "full_name",
            "username",
            "profile_photo",
            "cover_image",
            "bio",
            "selected_city",
            "area",
            "interests",
            "social_links",
            "profile_visibility",
            "created_at",
        ]

    def get_selected_city(self, obj):
        if obj.show_city_publicly and obj.selected_city:
            return CityListSerializer(obj.selected_city).data
        return None

    def get_interests(self, obj):
        if obj.show_interests_publicly:
            return InterestTagSerializer(obj.interests.filter(is_active=True), many=True).data
        return []

    def get_social_links(self, obj):
        if obj.show_social_links_publicly:
            return UserSocialLinkSerializer(obj.social_links.all(), many=True).data
        return []


class UserPrivacySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PersonalProfile
        fields = [
            "profile_visibility",
            "show_activity_publicly",
            "show_city_publicly",
            "show_interests_publicly",
            "show_social_links_publicly",
            "allow_connection_requests",
            "allow_messages_from",
        ]

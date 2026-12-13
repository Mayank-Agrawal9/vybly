from rest_framework import serializers

from apps.cities.models import City
from apps.creators.models import (
    CreatorAvailability,
    CreatorCategory,
    CreatorPortfolio,
    CreatorProfile,
    CreatorSocialLink,
)


class CreatorCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CreatorCategory
        fields = ["id", "name", "slug", "description", "icon", "display_order"]


class CreatorPortfolioSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreatorPortfolio
        fields = [
            "id",
            "title",
            "description",
            "media_type",
            "media_file",
            "external_url",
            "display_order",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CreatorSocialLinkSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source="platform.name", read_only=True)
    platform_slug = serializers.CharField(source="platform.slug", read_only=True)

    class Meta:
        model = CreatorSocialLink
        fields = ["id", "platform", "platform_name", "platform_slug", "url", "display_order"]
        read_only_fields = ["id", "platform_name", "platform_slug"]


class CreatorAvailabilitySerializer(serializers.ModelSerializer):
    is_available_for_collaborations = serializers.BooleanField(default=True, required=False)

    class Meta:
        model = CreatorAvailability
        fields = [
            "is_available_for_collaborations",
            "preferred_compensation",
            "notes",
            "next_available_from",
        ]


class CreatorListSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    categories = CreatorCategorySerializer(many=True, read_only=True)
    is_available_for_collaborations = serializers.BooleanField(
        source="availability.is_available_for_collaborations",
        read_only=True,
        default=False,
    )

    class Meta:
        model = CreatorProfile
        fields = [
            "id",
            "username",
            "display_name",
            "bio",
            "profile_image",
            "cover_image",
            "city",
            "city_name",
            "city_slug",
            "categories",
            "collaboration_interests",
            "is_available_for_collaborations",
            "publication_status",
            "is_featured",
        ]

    def get_username(self, obj):
        personal = getattr(obj.user, "personal_profile", None)
        return personal.username if personal else None


class CreatorDetailSerializer(CreatorListSerializer):
    portfolio_items = CreatorPortfolioSerializer(many=True, read_only=True)
    social_links = CreatorSocialLinkSerializer(many=True, read_only=True)
    availability = CreatorAvailabilitySerializer(read_only=True)

    class Meta(CreatorListSerializer.Meta):
        fields = CreatorListSerializer.Meta.fields + [
            "portfolio_items",
            "social_links",
            "availability",
            "created_at",
        ]


class CreatorProfileWriteSerializer(serializers.ModelSerializer):
    city = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.filter(is_active=True),
        required=False,
    )
    categories = serializers.PrimaryKeyRelatedField(
        queryset=CreatorCategory.objects.filter(is_active=True),
        many=True,
        required=False,
    )
    availability = CreatorAvailabilitySerializer(required=False)

    class Meta:
        model = CreatorProfile
        fields = [
            "display_name",
            "bio",
            "profile_image",
            "cover_image",
            "city",
            "categories",
            "collaboration_interests",
            "publication_status",
            "availability",
        ]

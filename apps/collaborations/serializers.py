from rest_framework import serializers

from apps.businesses.models import Business
from apps.cities.models import City
from apps.collaborations.models import (
    CollaborationApplication,
    CollaborationCategory,
    CollaborationInvitation,
    CollaborationOpportunity,
)
from apps.creators.models import CreatorCategory, CreatorProfile
from apps.creators.serializers import CreatorCategorySerializer


class CollaborationCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CollaborationCategory
        fields = ["id", "name", "slug", "description"]


class CollaborationOpportunitySerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)
    business_slug = serializers.CharField(source="business.slug", read_only=True)
    city_name = serializers.CharField(source="city.name", read_only=True)
    creator_categories_detail = CreatorCategorySerializer(
        source="creator_categories", many=True, read_only=True
    )

    class Meta:
        model = CollaborationOpportunity
        fields = [
            "id",
            "business",
            "business_name",
            "business_slug",
            "collaboration_category",
            "creator_categories",
            "creator_categories_detail",
            "city",
            "city_name",
            "title",
            "description",
            "goal",
            "is_onsite_required",
            "deliverables",
            "compensation_type",
            "compensation_details",
            "application_deadline",
            "terms",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CollaborationOpportunityWriteSerializer(serializers.ModelSerializer):
    business = serializers.PrimaryKeyRelatedField(queryset=Business.objects.all())
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True))
    creator_categories = serializers.PrimaryKeyRelatedField(
        queryset=CreatorCategory.objects.filter(is_active=True),
        many=True,
        required=False,
    )

    class Meta:
        model = CollaborationOpportunity
        fields = [
            "business",
            "collaboration_category",
            "creator_categories",
            "city",
            "title",
            "description",
            "goal",
            "is_onsite_required",
            "deliverables",
            "compensation_type",
            "compensation_details",
            "application_deadline",
            "terms",
            "status",
        ]


class CollaborationApplicationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollaborationApplication
        fields = ["pitch", "proposed_deliverables", "portfolio_links"]


class CollaborationApplicationSerializer(serializers.ModelSerializer):
    opportunity_title = serializers.CharField(source="opportunity.title", read_only=True)
    business_id = serializers.UUIDField(source="opportunity.business_id", read_only=True)
    business_name = serializers.CharField(source="opportunity.business.name", read_only=True)
    creator_name = serializers.CharField(source="creator.display_name", read_only=True)

    class Meta:
        model = CollaborationApplication
        fields = [
            "id",
            "opportunity",
            "opportunity_title",
            "business_id",
            "business_name",
            "creator",
            "creator_name",
            "pitch",
            "proposed_deliverables",
            "portfolio_links",
            "status",
            "decision_note",
            "reviewed_at",
            "created_at",
        ]


class CollaborationDecisionSerializer(serializers.Serializer):
    decision_note = serializers.CharField(required=False, allow_blank=True, default="")


class CollaborationInvitationSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)
    creator_name = serializers.CharField(source="creator.display_name", read_only=True)

    class Meta:
        model = CollaborationInvitation
        fields = [
            "id",
            "business",
            "business_name",
            "opportunity",
            "creator",
            "creator_name",
            "message",
            "status",
            "responded_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "responded_at", "created_at"]

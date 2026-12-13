from rest_framework import serializers

from apps.businesses.serializers import BusinessListSerializer
from apps.community.serializers import PostListSerializer
from apps.creators.serializers import CreatorListSerializer
from apps.places.serializers import PlaceListSerializer
from apps.saved_items.models import SavedItem, SavedItemTypeChoices


class SavedItemCreateSerializer(serializers.Serializer):
    item_type = serializers.ChoiceField(choices=SavedItemTypeChoices.choices)
    item_id = serializers.UUIDField()


class SavedItemSerializer(serializers.ModelSerializer):
    item_detail = serializers.SerializerMethodField()

    class Meta:
        model = SavedItem
        fields = ["id", "item_type", "item_detail", "created_at"]

    def get_item_detail(self, obj):
        if obj.item_type == SavedItemTypeChoices.PLACE and obj.place:
            return PlaceListSerializer(obj.place).data
        if obj.item_type == SavedItemTypeChoices.BUSINESS and obj.business:
            return BusinessListSerializer(obj.business).data
        if obj.item_type == SavedItemTypeChoices.CREATOR and obj.creator:
            return CreatorListSerializer(obj.creator).data
        if obj.item_type == SavedItemTypeChoices.POST and obj.post:
            return PostListSerializer(obj.post, context=self.context).data
        if obj.item_type == SavedItemTypeChoices.EVENT and getattr(obj, "event", None):
            from apps.events.serializers import EventListSerializer

            return EventListSerializer(obj.event).data
        if obj.item_type == SavedItemTypeChoices.PLAN and getattr(obj, "plan", None):
            from apps.plans.serializers import PlanListSerializer

            return PlanListSerializer(obj.plan).data
        return None

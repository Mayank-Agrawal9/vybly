from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers

from apps.cities.models import City
from apps.common.models import PublicationStatusChoices
from apps.places.models import (
    Place,
    PlaceBusinessRelation,
    PlaceCategory,
    PlaceImage,
    PlaceOpeningHour,
)


class PlaceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PlaceCategory
        fields = ["id", "name", "slug", "description", "icon", "image", "display_order"]


class PlaceImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlaceImage
        fields = ["id", "image", "caption", "display_order"]


class PlaceOpeningHourSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlaceOpeningHour
        fields = ["id", "day_of_week", "open_time", "close_time", "is_closed"]


class PlaceLinkedBusinessSerializer(serializers.ModelSerializer):
    business_id = serializers.UUIDField(source="business.id", read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True)
    business_slug = serializers.CharField(source="business.slug", read_only=True)
    business_logo = serializers.ImageField(source="business.logo", read_only=True)

    class Meta:
        model = PlaceBusinessRelation
        fields = ["id", "business_id", "business_name", "business_slug", "business_logo", "relation_type", "notes"]


class PlaceListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)

    class Meta:
        model = Place
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "category_name",
            "category_slug",
            "city",
            "city_name",
            "city_slug",
            "area",
            "address",
            "latitude",
            "longitude",
            "cover_image",
            "publication_status",
            "is_trending",
            "is_featured",
            "published_at",
        ]


class PlaceDetailSerializer(PlaceListSerializer):
    gallery = PlaceImageSerializer(many=True, read_only=True)
    opening_hours = PlaceOpeningHourSerializer(many=True, read_only=True)
    linked_businesses = serializers.SerializerMethodField()

    class Meta(PlaceListSerializer.Meta):
        fields = PlaceListSerializer.Meta.fields + ["gallery", "opening_hours", "linked_businesses", "created_at"]

    def get_linked_businesses(self, obj):
        relations = [
            rel
            for rel in obj.business_relations.all()
            if rel.business.publication_status == PublicationStatusChoices.PUBLISHED
        ]
        return PlaceLinkedBusinessSerializer(relations, many=True).data


class PlaceWriteSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True))
    category = serializers.PrimaryKeyRelatedField(queryset=PlaceCategory.objects.filter(is_active=True))

    class Meta:
        model = Place
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "city",
            "area",
            "address",
            "latitude",
            "longitude",
            "cover_image",
            "publication_status",
            "is_trending",
            "is_featured",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        if not validated_data.get("slug"):
            base_slug = slugify(validated_data["name"])
            slug = base_slug
            counter = 1
            while Place.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            validated_data["slug"] = slug

        if validated_data.get("publication_status") == PublicationStatusChoices.PUBLISHED:
            validated_data["published_at"] = timezone.now()
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if (
            validated_data.get("publication_status") == PublicationStatusChoices.PUBLISHED
            and not instance.published_at
        ):
            validated_data["published_at"] = timezone.now()
        return super().update(instance, validated_data)

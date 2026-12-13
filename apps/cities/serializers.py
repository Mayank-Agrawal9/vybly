from rest_framework import serializers

from apps.cities.models import City, CityArea, CityCategory, Country, State


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ["id", "name", "code", "phone_code", "flag_emoji", "is_default"]


class StateSerializer(serializers.ModelSerializer):
    country_name = serializers.CharField(source="country.name", read_only=True)

    class Meta:
        model = State
        fields = ["id", "name", "code", "country", "country_name"]


class CityCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CityCategory
        fields = ["id", "name", "slug", "description", "icon"]


class CityAreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = CityArea
        fields = ["id", "name", "slug"]


class CityListSerializer(serializers.ModelSerializer):
    state_name = serializers.CharField(source="state.name", read_only=True)
    country_name = serializers.CharField(source="country.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = City
        fields = [
            "id",
            "name",
            "slug",
            "state_name",
            "country_name",
            "category_name",
            "timezone",
            "description",
            "cover_image",
            "is_active",
            "is_featured",
        ]


class CityDetailSerializer(CityListSerializer):
    areas = serializers.SerializerMethodField()

    class Meta(CityListSerializer.Meta):
        fields = CityListSerializer.Meta.fields + ["areas"]

    def get_areas(self, obj):
        return CityAreaSerializer(obj.areas.filter(is_active=True), many=True).data


class ChangeCitySerializer(serializers.Serializer):
    city_id = serializers.UUIDField(required=False)
    city_slug = serializers.SlugField(required=False)

    def validate(self, attrs):
        city_id = attrs.get("city_id")
        city_slug = attrs.get("city_slug")
        if not city_id and not city_slug:
            raise serializers.ValidationError("Provide either city_id or city_slug.")

        qs = City.objects.select_related("state", "country").filter(is_active=True)
        city = qs.filter(id=city_id).first() if city_id else qs.filter(slug=city_slug).first()
        if not city:
            raise serializers.ValidationError({"city": "Active city not found."})
        attrs["city"] = city
        return attrs

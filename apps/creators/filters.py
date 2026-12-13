from django_filters import rest_framework as filters

from apps.creators.models import CreatorProfile


class CreatorFilter(filters.FilterSet):
    city = filters.CharFilter(field_name="city__slug", lookup_expr="iexact")
    city_id = filters.UUIDFilter(field_name="city_id")
    category = filters.CharFilter(field_name="categories__slug", lookup_expr="iexact")
    available = filters.BooleanFilter(field_name="availability__is_available_for_collaborations")

    class Meta:
        model = CreatorProfile
        fields = ["city", "city_id", "category", "available"]

from django_filters import rest_framework as filters

from apps.places.models import Place


class PlaceFilter(filters.FilterSet):
    city = filters.CharFilter(field_name="city__slug", lookup_expr="iexact")
    city_id = filters.UUIDFilter(field_name="city_id")
    category = filters.CharFilter(field_name="category__slug", lookup_expr="iexact")
    category_id = filters.UUIDFilter(field_name="category_id")
    area = filters.CharFilter(field_name="area", lookup_expr="icontains")
    trending = filters.BooleanFilter(field_name="is_trending")

    class Meta:
        model = Place
        fields = ["city", "city_id", "category", "category_id", "area", "trending"]

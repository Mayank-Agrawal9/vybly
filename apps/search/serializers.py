from rest_framework import serializers

from apps.search.models import RecentSearch, SearchSuggestion


class RecentSearchSerializer(serializers.ModelSerializer):
    city_slug = serializers.CharField(source="city.slug", read_only=True, default=None)

    class Meta:
        model = RecentSearch
        fields = ["id", "query", "city_slug", "created_at"]


class SearchSuggestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchSuggestion
        fields = ["id", "query", "category_type", "popularity_score"]

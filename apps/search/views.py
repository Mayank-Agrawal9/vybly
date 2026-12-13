from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.discovery.services import resolve_city_context
from apps.search.models import RecentSearch, SearchSuggestion
from apps.search.serializers import RecentSearchSerializer, SearchSuggestionSerializer
from apps.search.services import perform_global_search


class GlobalSearchAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="City-aware global search across people, places, businesses, creators, events, posts")
    def get(self, request):
        query = request.query_params.get("q", "").strip()
        entity_type = request.query_params.get("type")
        city_slug = request.query_params.get("city")
        try:
            limit = min(max(int(request.query_params.get("limit", 10)), 1), 50)
        except ValueError:
            limit = 10

        data = perform_global_search(
            request=request,
            query=query,
            entity_type=entity_type,
            city_slug=city_slug,
            limit=limit,
        )
        return success_response(data=data, message="Search results retrieved successfully.")


class SearchSuggestionsAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = SearchSuggestionSerializer

    def get_queryset(self):
        q = self.request.query_params.get("q", "").strip()
        city = resolve_city_context(self.request.user, self.request.query_params.get("city"))
        qs = SearchSuggestion.objects.filter(is_active=True)
        if city:
            qs = qs.filter(city=city)
        if q:
            qs = qs.filter(query__icontains=q)
        return qs.order_by("-popularity_score", "query")[:10]


class RecentSearchAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="List user's recent searches")
    def get(self, request):
        recent = RecentSearch.objects.select_related("city").filter(user=request.user)[:20]
        return success_response(
            data=RecentSearchSerializer(recent, many=True).data,
            message="Recent searches retrieved successfully.",
        )

    @extend_schema(summary="Clear user's recent search history")
    def delete(self, request):
        deleted, _ = RecentSearch.objects.filter(user=request.user).delete()
        return success_response(
            data={"deleted_count": deleted},
            message="Recent searches cleared successfully.",
            status_code=status.HTTP_200_OK,
        )

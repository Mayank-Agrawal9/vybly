from django.apps import apps
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.cities.services import get_user_current_city
from apps.common.models import PublicationStatusChoices
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.places.filters import PlaceFilter
from apps.places.models import Place, PlaceCategory
from apps.places.permissions import IsPlaceAdminOrContributor
from apps.places.selectors import (
    get_related_places_queryset,
    get_trending_places_queryset,
    get_visible_places_queryset,
)
from apps.places.serializers import (
    PlaceCategorySerializer,
    PlaceDetailSerializer,
    PlaceListSerializer,
    PlaceWriteSerializer,
)


class PlaceViewSet(viewsets.ModelViewSet):
    permission_classes = [IsPlaceAdminOrContributor]
    filterset_class = PlaceFilter
    search_fields = ["name", "description", "area", "address", "category__name"]
    ordering_fields = ["name", "created_at", "is_trending", "is_featured"]
    lookup_field = "slug"

    def get_queryset(self):
        return get_visible_places_queryset(self.request.user)

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return PlaceWriteSerializer
        if self.action == "retrieve":
            return PlaceDetailSerializer
        return PlaceListSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(
            data=self.get_serializer(instance).data,
            message="Place retrieved successfully.",
        )


class PlaceCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlaceCategorySerializer
    queryset = PlaceCategory.objects.filter(is_active=True)


class TrendingPlacesListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlaceListSerializer

    def get_queryset(self):
        city_slug = self.request.query_params.get("city")
        qs = get_trending_places_queryset()
        if city_slug:
            qs = qs.filter(city__slug__iexact=city_slug)
        elif self.request.user.is_authenticated:
            city = get_user_current_city(self.request.user)
            if city:
                qs = qs.filter(city=city)
        return qs


class RelatedPlacesListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlaceListSerializer

    def get_queryset(self):
        place = get_object_or_404(
            Place,
            slug=self.kwargs["slug"],
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        return get_related_places_queryset(place)


class SavePlaceAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Save a place to saved items")
    def post(self, request, id):
        place = get_object_or_404(
            Place,
            id=id,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        if apps.is_installed("apps.saved_items"):
            from apps.saved_items.services import save_entity

            saved, created = save_entity(request.user, "place", place)
            return success_response(
                data={"saved": True, "saved_item_id": str(saved.id), "place_id": str(place.id)},
                message="Place saved successfully." if created else "Place is already saved.",
                status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )
        return success_response(data={"saved": True, "place_id": str(place.id)}, message="Place saved.")

    @extend_schema(summary="Remove a place from saved items")
    def delete(self, request, id):
        place = get_object_or_404(Place, id=id)
        if apps.is_installed("apps.saved_items"):
            from apps.saved_items.services import unsave_entity

            unsave_entity(request.user, "place", place)
        return success_response(data={"saved": False, "place_id": str(place.id)}, message="Place removed from saved items.")

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.places.views import (
    PlaceCategoryListAPIView,
    PlaceViewSet,
    RelatedPlacesListAPIView,
    SavePlaceAPIView,
    TrendingPlacesListAPIView,
)

router = DefaultRouter()
router.register("places", PlaceViewSet, basename="places")

urlpatterns = [
    path("places/categories/", PlaceCategoryListAPIView.as_view(), name="place-categories"),
    path("places/trending/", TrendingPlacesListAPIView.as_view(), name="place-trending"),
    path("places/<slug:slug>/related/", RelatedPlacesListAPIView.as_view(), name="place-related"),
    path("places/<uuid:id>/save/", SavePlaceAPIView.as_view(), name="place-save"),
    path("", include(router.urls)),
]

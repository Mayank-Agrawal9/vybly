from django.urls import path

from apps.discovery.views import (
    ExploreBusinessesAPIView,
    ExploreCreatorsAPIView,
    ExploreEventsAPIView,
    ExploreOverviewAPIView,
    ExplorePeopleAPIView,
    ExplorePlacesAPIView,
    HomeDashboardAPIView,
)

urlpatterns = [
    path("home/", HomeDashboardAPIView.as_view(), name="home-dashboard"),
    path("explore/", ExploreOverviewAPIView.as_view(), name="explore-overview"),
    path("explore/people/", ExplorePeopleAPIView.as_view(), name="explore-people"),
    path("explore/places/", ExplorePlacesAPIView.as_view(), name="explore-places"),
    path("explore/businesses/", ExploreBusinessesAPIView.as_view(), name="explore-businesses"),
    path("explore/creators/", ExploreCreatorsAPIView.as_view(), name="explore-creators"),
    path("explore/events/", ExploreEventsAPIView.as_view(), name="explore-events"),
]

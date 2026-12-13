from django.urls import path

from apps.cities.views import ChangeUserCityAPIView, CityDetailAPIView, CityListAPIView, CitySearchAPIView

urlpatterns = [
    path("cities/", CityListAPIView.as_view(), name="city-list"),
    path("cities/search/", CitySearchAPIView.as_view(), name="city-search"),
    path("cities/<slug:slug>/", CityDetailAPIView.as_view(), name="city-detail"),
    path("users/me/change-city/", ChangeUserCityAPIView.as_view(), name="user-change-city"),
]

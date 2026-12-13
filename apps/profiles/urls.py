from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.profiles.views import (
    InterestTagListAPIView,
    MyProfileAPIView,
    PublicProfileActivityAPIView,
    PublicProfileDetailAPIView,
    UserSettingsAPIView,
    UserSocialLinkViewSet,
)

router = DefaultRouter()
router.register("users/me/social-links", UserSocialLinkViewSet, basename="user-social-links")

urlpatterns = [
    path("interests/", InterestTagListAPIView.as_view(), name="interest-list"),
    path("users/me/profile/", MyProfileAPIView.as_view(), name="user-me-profile"),
    path("users/me/settings/", UserSettingsAPIView.as_view(), name="user-me-settings"),
    path("", include(router.urls)),
    path("users/<str:username>/", PublicProfileDetailAPIView.as_view(), name="user-public-profile"),
    path(
        "users/<str:username>/activity/",
        PublicProfileActivityAPIView.as_view(),
        name="user-public-activity",
    ),
]

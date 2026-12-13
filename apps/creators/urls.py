from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.creators.views import (
    CreatorActivateAPIView,
    CreatorCategoryListAPIView,
    CreatorDetailByUsernameAPIView,
    CreatorListAPIView,
    CreatorPortfolioViewSet,
    CreatorProfileUpdateAPIView,
)

router = DefaultRouter()
router.register("creators/portfolio", CreatorPortfolioViewSet, basename="creator-portfolio")

urlpatterns = [
    path("creators/activate/", CreatorActivateAPIView.as_view(), name="creator-activate"),
    path("creators/categories/", CreatorCategoryListAPIView.as_view(), name="creator-categories"),
    path("creators/profile/", CreatorProfileUpdateAPIView.as_view(), name="creator-profile-update"),
    path("", include(router.urls)),
    path("creators/", CreatorListAPIView.as_view(), name="creator-list"),
    path("creators/<str:username>/", CreatorDetailByUsernameAPIView.as_view(), name="creator-detail"),
]

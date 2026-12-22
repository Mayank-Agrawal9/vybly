from django.urls import path

from apps.analytics.views import (
    BusinessAnalyticsAPIView,
    CreatorAnalyticsAPIView,
    PlatformAnalyticsAPIView,
)

urlpatterns = [
    path("analytics/business/<uuid:id>/", BusinessAnalyticsAPIView.as_view(), name="analytics-business"),
    path("analytics/creator/", CreatorAnalyticsAPIView.as_view(), name="analytics-creator"),
    path("analytics/platform/", PlatformAnalyticsAPIView.as_view(), name="analytics-platform"),
]

from django.urls import path

from apps.businesses.views import (
    BusinessCategoryListAPIView,
    BusinessDashboardAPIView,
    BusinessDetailUpdateAPIView,
    BusinessEnquiryListCreateAPIView,
    BusinessEventCreateAPIView,
    BusinessFollowAPIView,
    BusinessListCreateAPIView,
    BusinessMemberListCreateAPIView,
    BusinessOfferListCreateAPIView,
    BusinessOpeningHoursUpdateAPIView,
    BusinessPostListCreateAPIView,
    BusinessPublishAPIView,
    BusinessSaveAPIView,
    BusinessSettingsUpdateAPIView,
)

urlpatterns = [
    path("businesses/", BusinessListCreateAPIView.as_view(), name="business-list-create"),
    path("businesses/categories/", BusinessCategoryListAPIView.as_view(), name="business-categories"),
    path("businesses/<uuid:id>/publish/", BusinessPublishAPIView.as_view(), name="business-publish"),
    path("businesses/<uuid:id>/follow/", BusinessFollowAPIView.as_view(), name="business-follow"),
    path("businesses/<uuid:id>/save/", BusinessSaveAPIView.as_view(), name="business-save"),
    path("businesses/<uuid:id>/dashboard/", BusinessDashboardAPIView.as_view(), name="business-dashboard"),
    path("businesses/<uuid:id>/posts/", BusinessPostListCreateAPIView.as_view(), name="business-posts"),
    path("businesses/<uuid:id>/offers/", BusinessOfferListCreateAPIView.as_view(), name="business-offers"),
    path("businesses/<uuid:id>/events/", BusinessEventCreateAPIView.as_view(), name="business-events"),
    path("businesses/<uuid:id>/enquiries/", BusinessEnquiryListCreateAPIView.as_view(), name="business-enquiries"),
    path("businesses/<uuid:id>/members/", BusinessMemberListCreateAPIView.as_view(), name="business-members"),
    path("businesses/<uuid:id>/settings/", BusinessSettingsUpdateAPIView.as_view(), name="business-settings"),
    path(
        "businesses/<uuid:id>/opening-hours/",
        BusinessOpeningHoursUpdateAPIView.as_view(),
        name="business-opening-hours",
    ),
    path("businesses/<str:identifier>/", BusinessDetailUpdateAPIView.as_view(), name="business-detail-update"),
]

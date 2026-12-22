from django.urls import path

from apps.moderation.views import (
    AdminReportReviewAPIView,
    AdminReportsListAPIView,
    AdminSuspendUserAPIView,
    AdminUnsuspendUserAPIView,
    BlockedUsersListAPIView,
    BlockUserAPIView,
    CommunityGuidelinesAPIView,
    ContentVisibilitySettingsAPIView,
    MuteUserAPIView,
)

urlpatterns = [
    path("users/<uuid:id>/block/", BlockUserAPIView.as_view(), name="user-block"),
    path("users/me/blocked/", BlockedUsersListAPIView.as_view(), name="user-blocked-list"),
    path("users/<uuid:id>/mute/", MuteUserAPIView.as_view(), name="user-mute"),
    path(
        "users/me/visibility-settings/",
        ContentVisibilitySettingsAPIView.as_view(),
        name="user-visibility-settings",
    ),
    path("guidelines/", CommunityGuidelinesAPIView.as_view(), name="community-guidelines"),
    path("admin-panel/reports/", AdminReportsListAPIView.as_view(), name="admin-reports-list"),
    path("admin-panel/reports/<uuid:id>/review/", AdminReportReviewAPIView.as_view(), name="admin-report-review"),
    path("admin-panel/users/<uuid:id>/suspend/", AdminSuspendUserAPIView.as_view(), name="admin-user-suspend"),
    path("admin-panel/users/<uuid:id>/unsuspend/", AdminUnsuspendUserAPIView.as_view(), name="admin-user-unsuspend"),
]

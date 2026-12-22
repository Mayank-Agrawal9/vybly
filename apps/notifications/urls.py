from django.urls import path

from apps.notifications.views import (
    NotificationDetailActionAPIView,
    NotificationDeviceListCreateAPIView,
    NotificationListAPIView,
    NotificationMarkReadAPIView,
    NotificationPreferenceAPIView,
    NotificationReadAllAPIView,
    NotificationUnreadCountAPIView,
)

urlpatterns = [
    path("notifications/", NotificationListAPIView.as_view(), name="notifications-list"),
    path("notifications/unread-count/", NotificationUnreadCountAPIView.as_view(), name="notifications-unread-count"),
    path("notifications/read-all/", NotificationReadAllAPIView.as_view(), name="notifications-read-all"),
    path("notifications/preferences/", NotificationPreferenceAPIView.as_view(), name="notifications-preferences"),
    path("notifications/devices/", NotificationDeviceListCreateAPIView.as_view(), name="notifications-devices"),
    path("notifications/<uuid:id>/read/", NotificationMarkReadAPIView.as_view(), name="notification-mark-read"),
    path("notifications/<uuid:id>/", NotificationDetailActionAPIView.as_view(), name="notification-delete"),
]

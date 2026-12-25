from django.urls import path

from apps.notifications.views import (
    AdminBroadcastPushAPIView,
    NotificationDetailActionAPIView,
    NotificationDeviceDeleteAPIView,
    NotificationDeviceListCreateAPIView,
    NotificationDeviceUnregisterAPIView,
    NotificationListAPIView,
    NotificationMarkReadAPIView,
    NotificationPreferenceAPIView,
    NotificationReadAllAPIView,
    NotificationUnreadCountAPIView,
    TestPushNotificationAPIView,
)

urlpatterns = [
    path("notifications/", NotificationListAPIView.as_view(), name="notifications-list"),
    path("notifications/unread-count/", NotificationUnreadCountAPIView.as_view(), name="notifications-unread-count"),
    path("notifications/read-all/", NotificationReadAllAPIView.as_view(), name="notifications-read-all"),
    path("notifications/preferences/", NotificationPreferenceAPIView.as_view(), name="notifications-preferences"),
    path("notifications/devices/", NotificationDeviceListCreateAPIView.as_view(), name="notifications-devices"),
    path("notifications/devices/unregister/", NotificationDeviceUnregisterAPIView.as_view(), name="notifications-devices-unregister"),
    path("notifications/devices/<uuid:id>/", NotificationDeviceDeleteAPIView.as_view(), name="notifications-device-delete"),
    path("notifications/test-push/", TestPushNotificationAPIView.as_view(), name="notifications-test-push"),
    path("notifications/<uuid:id>/read/", NotificationMarkReadAPIView.as_view(), name="notification-mark-read"),
    path("notifications/<uuid:id>/", NotificationDetailActionAPIView.as_view(), name="notification-delete"),
    path("admin-panel/notifications/broadcast/", AdminBroadcastPushAPIView.as_view(), name="admin-notifications-broadcast"),
]

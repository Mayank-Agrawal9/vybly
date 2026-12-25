from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.notifications.models import (
    Notification,
    NotificationCategoryChoices,
    NotificationDevice,
    NotificationPreference,
)
from apps.notifications.providers import get_push_provider
from apps.notifications.serializers import (
    AdminBroadcastPushSerializer,
    NotificationDeviceSerializer,
    NotificationPreferenceSerializer,
    NotificationSerializer,
    TestPushSerializer,
    UnregisterDeviceSerializer,
)
from apps.notifications.services import (
    create_notification,
    mark_all_notifications_read,
    mark_notification_read,
)
from apps.notifications.tasks import send_topic_push_task

User = get_user_model()


class NotificationListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = NotificationSerializer
    filterset_fields = ["category", "is_read"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return Notification.objects.select_related("actor__personal_profile").filter(
            recipient=self.request.user
        )


class NotificationUnreadCountAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Get unread notification count")
    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return success_response(
            data={"unread_count": count},
            message="Unread notification count retrieved successfully.",
        )


class NotificationDetailActionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Delete a notification")
    def delete(self, request, id):
        notif = get_object_or_404(Notification, id=id, recipient=request.user)
        notif.delete()
        return success_response(data={}, message="Notification deleted successfully.")


class NotificationMarkReadAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Mark a single notification as read")
    def post(self, request, id):
        notif = get_object_or_404(Notification, id=id, recipient=request.user)
        updated = mark_notification_read(request.user, notif)
        return success_response(
            data=NotificationSerializer(updated).data,
            message="Notification marked as read.",
        )


class NotificationReadAllAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Mark all notifications as read")
    def post(self, request):
        updated_count = mark_all_notifications_read(request.user)
        return success_response(
            data={"marked_read_count": updated_count},
            message="All notifications marked as read.",
        )


class NotificationPreferenceAPIView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = NotificationPreferenceSerializer
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        prefs, _ = NotificationPreference.objects.get_or_create(user=self.request.user)
        return prefs

    def retrieve(self, request, *args, **kwargs):
        return success_response(
            data=self.get_serializer(self.get_object()).data,
            message="Notification preferences retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=serializer.data,
            message="Notification preferences updated successfully.",
        )


class NotificationDeviceListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = NotificationDeviceSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return NotificationDevice.objects.none()
        return NotificationDevice.objects.filter(user=self.request.user, is_active=True)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        device, _ = NotificationDevice.objects.update_or_create(
            device_token=data["device_token"],
            defaults={
                "user": request.user,
                "platform": data["platform"],
                "device_name": data.get("device_name", ""),
                "app_version": data.get("app_version", ""),
                "is_active": True,
            },
        )
        return success_response(
            data=NotificationDeviceSerializer(device).data,
            message="FCM device token registered successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class NotificationDeviceDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Remove or deactivate a registered FCM device")
    def delete(self, request, id):
        device = get_object_or_404(NotificationDevice, id=id, user=request.user)
        device.is_active = False
        device.save(update_fields=["is_active", "last_seen_at", "updated_at"])
        return success_response(data={}, message="Notification device deactivated.")


class NotificationDeviceUnregisterAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=UnregisterDeviceSerializer, summary="Unregister an FCM device token (e.g., on logout)")
    def post(self, request):
        serializer = UnregisterDeviceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = NotificationDevice.objects.filter(
            user=request.user,
            device_token=serializer.validated_data["device_token"],
        ).update(is_active=False)
        return success_response(
            data={"deactivated_count": updated},
            message="Device token unregistered successfully.",
        )


class TestPushNotificationAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=TestPushSerializer, summary="Send a test Firebase push notification to current user's active devices")
    def post(self, request):
        serializer = TestPushSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = list(
            NotificationDevice.objects.filter(
                user=request.user, is_active=True
            ).values_list("device_token", flat=True)
        )
        if not tokens:
            return success_response(
                data={"sent": False, "reason": "No active FCM devices registered."},
                message="No active devices found.",
            )

        provider = get_push_provider()
        result = provider.send_multicast(
            tokens=tokens,
            title=serializer.validated_data["title"],
            body=serializer.validated_data["body"],
            data={"category": "test_push"},
        )
        if result.invalid_tokens:
            NotificationDevice.objects.filter(
                device_token__in=result.invalid_tokens
            ).update(is_active=False)

        return success_response(
            data={
                "sent": result.success_count > 0,
                "success_count": result.success_count,
                "failure_count": result.failure_count,
                "deactivated_count": len(result.invalid_tokens),
            },
            message="Test push notification processed.",
        )


class AdminBroadcastPushAPIView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(request=AdminBroadcastPushSerializer, summary="Admin broadcast push notification via Firebase topic or user list")
    def post(self, request):
        serializer = AdminBroadcastPushSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        topic = (data.get("topic") or "").strip()
        user_ids = data.get("user_ids") or []
        dispatched_users = 0

        if topic:
            send_topic_push_task.delay(
                topic=topic,
                title=data["title"],
                body=data.get("body", ""),
                data={"deep_link": data.get("deep_link", ""), "category": NotificationCategoryChoices.CITY_ACTIVITY},
            )

        if user_ids:
            users = User.objects.filter(id__in=user_ids, is_active=True, is_suspended=False)
            for target_user in users:
                create_notification(
                    recipient=target_user,
                    category=NotificationCategoryChoices.CITY_ACTIVITY,
                    title=data["title"],
                    body=data.get("body", ""),
                    deep_link=data.get("deep_link", ""),
                )
                dispatched_users += 1

        return success_response(
            data={"topic": topic or None, "dispatched_users": dispatched_users},
            message="Broadcast notification queued successfully.",
        )

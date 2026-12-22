from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.notifications.models import (
    Notification,
    NotificationDevice,
    NotificationPreference,
)
from apps.notifications.serializers import (
    NotificationDeviceSerializer,
    NotificationPreferenceSerializer,
    NotificationSerializer,
)
from apps.notifications.services import mark_all_notifications_read, mark_notification_read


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
        device, _ = NotificationDevice.objects.update_or_create(
            device_token=serializer.validated_data["device_token"],
            defaults={
                "user": request.user,
                "platform": serializer.validated_data["platform"],
                "is_active": True,
            },
        )
        return success_response(
            data=NotificationDeviceSerializer(device).data,
            message="Notification device registered successfully.",
            status_code=status.HTTP_201_CREATED,
        )

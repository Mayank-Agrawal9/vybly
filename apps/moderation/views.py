from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.moderation.models import (
    CommunityGuidelines,
    ContentVisibilitySettings,
    ModerationAction,
    ModerationActionTypeChoices,
    UserBlock,
)
from apps.moderation.serializers import (
    AdminModerationReviewSerializer,
    BlockUserInputSerializer,
    CommunityGuidelinesSerializer,
    ContentVisibilitySettingsSerializer,
    ModerationActionSerializer,
    SuspendUserSerializer,
    UserBlockSerializer,
)
from apps.moderation.services import (
    block_user,
    execute_moderation_on_report,
    mute_user,
    unblock_user,
    unmute_user,
)
from apps.reports.models import ContentReport
from apps.reports.serializers import ContentReportSerializer

User = get_user_model()


class BlockUserAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=BlockUserInputSerializer, summary="Block a user")
    def post(self, request, id):
        target = get_object_or_404(User, id=id)
        serializer = BlockUserInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        block_obj, created = block_user(
            request.user, target, reason=serializer.validated_data.get("reason", "")
        )
        return success_response(
            data=UserBlockSerializer(block_obj).data,
            message="User blocked successfully." if created else "User is already blocked.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(summary="Unblock a user")
    def delete(self, request, id):
        target = get_object_or_404(User, id=id)
        unblock_user(request.user, target)
        return success_response(
            data={"unblocked_user_id": str(target.id)},
            message="User unblocked successfully.",
        )


class BlockedUsersListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = UserBlockSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserBlock.objects.none()
        return UserBlock.objects.select_related("blocked__personal_profile").filter(
            blocker=self.request.user
        )


class MuteUserAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Mute a user")
    def post(self, request, id):
        target = get_object_or_404(User, id=id)
        _, created = mute_user(request.user, target)
        return success_response(
            data={"muted": True, "user_id": str(target.id)},
            message="User muted." if created else "User already muted.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(summary="Unmute a user")
    def delete(self, request, id):
        target = get_object_or_404(User, id=id)
        unmute_user(request.user, target)
        return success_response(data={"muted": False, "user_id": str(target.id)}, message="User unmuted.")


class ContentVisibilitySettingsAPIView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = ContentVisibilitySettingsSerializer
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        obj, _ = ContentVisibilitySettings.objects.get_or_create(user=self.request.user)
        return obj

    def retrieve(self, request, *args, **kwargs):
        return success_response(
            data=self.get_serializer(self.get_object()).data,
            message="Content visibility settings retrieved.",
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=serializer.data,
            message="Content visibility settings updated.",
        )


class CommunityGuidelinesAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Get active community guidelines")
    def get(self, request):
        guideline = CommunityGuidelines.objects.filter(is_active=True).order_by("-created_at").first()
        return success_response(
            data=CommunityGuidelinesSerializer(guideline).data if guideline else None,
            message="Community guidelines retrieved successfully.",
        )


class AdminReportsListAPIView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    serializer_class = ContentReportSerializer
    filterset_fields = ["status", "target_type", "reason"]

    def get_queryset(self):
        return ContentReport.objects.all()


class AdminReportReviewAPIView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(request=AdminModerationReviewSerializer, summary="Admin review and moderate reported content")
    def post(self, request, id):
        report = get_object_or_404(ContentReport, id=id)
        serializer = AdminModerationReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = execute_moderation_on_report(
            moderator=request.user,
            report=report,
            action_type=serializer.validated_data["action_type"],
            reason=serializer.validated_data.get("reason", ""),
            resolution_note=serializer.validated_data.get("resolution_note", ""),
        )
        return success_response(
            data={
                "report": ContentReportSerializer(report).data,
                "action": ModerationActionSerializer(action).data,
            },
            message="Moderation action executed successfully.",
        )


class AdminSuspendUserAPIView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(request=SuspendUserSerializer, summary="Admin suspend a user account")
    def post(self, request, id):
        target = get_object_or_404(User, id=id)
        serializer = SuspendUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get("reason", "")
        target.suspend(reason=reason)
        ModerationAction.objects.create(
            moderator=request.user,
            action_type=ModerationActionTypeChoices.SUSPEND_USER,
            reason=reason,
            target_user=target,
        )
        return success_response(
            data={"user_id": str(target.id), "is_suspended": True},
            message="User account suspended.",
        )


class AdminUnsuspendUserAPIView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(summary="Admin unsuspend a user account")
    def post(self, request, id):
        target = get_object_or_404(User, id=id)
        target.unsuspend()
        ModerationAction.objects.create(
            moderator=request.user,
            action_type=ModerationActionTypeChoices.UNSUSPEND_USER,
            target_user=target,
        )
        return success_response(
            data={"user_id": str(target.id), "is_suspended": False},
            message="User account unsuspended.",
        )

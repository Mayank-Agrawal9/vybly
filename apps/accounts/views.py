from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AccountModeChoices
from apps.accounts.serializers import (
    AccountDeletionRequestSerializer,
    ModeActionSerializer,
    ModeSwitchSerializer,
)
from apps.accounts.services import (
    activate_mode,
    get_activated_modes,
    get_mode_eligibility,
    request_account_deletion,
    switch_mode,
)
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response


class ModesListAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="List account modes and activation eligibility")
    def get(self, request):
        activated = set(get_activated_modes(request.user))
        eligibility = get_mode_eligibility(request.user)
        modes = [
            {
                "mode": choice.value,
                "label": choice.label,
                "is_activated": choice.value in activated,
                "is_eligible": eligibility.get(choice.value, False),
                "is_current": request.user.active_mode == choice.value,
            }
            for choice in AccountModeChoices
        ]
        return success_response(
            data={
                "current_mode": request.user.active_mode,
                "modes": modes,
            },
            message="Account modes retrieved successfully.",
        )


class ActivateModeAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ModeActionSerializer, summary="Activate an account mode")
    def post(self, request):
        serializer = ModeActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mode = serializer.validated_data["mode"]
        switch = serializer.validated_data.get("switch", True)
        mode_obj = activate_mode(request.user, mode, switch=switch)
        return success_response(
            data={
                "activated_mode": mode_obj.mode,
                "current_mode": request.user.active_mode,
                "activated_modes": get_activated_modes(request.user),
            },
            message=f"{mode.title()} mode activated successfully.",
            status_code=status.HTTP_200_OK,
        )


class SwitchModeAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ModeSwitchSerializer, summary="Switch currently selected account mode")
    def post(self, request):
        serializer = ModeSwitchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mode = serializer.validated_data["mode"]
        switch_mode(request.user, mode)
        return success_response(
            data={
                "current_mode": request.user.active_mode,
                "activated_modes": get_activated_modes(request.user),
            },
            message=f"Switched to {mode.title()} mode.",
        )


class CurrentModeAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Get currently selected account mode")
    def get(self, request):
        return success_response(
            data={
                "current_mode": request.user.active_mode,
                "activated_modes": get_activated_modes(request.user),
            },
            message="Current account mode retrieved successfully.",
        )


class AccountDeletionRequestAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AccountDeletionRequestSerializer, summary="Request account deletion")
    def post(self, request):
        serializer = AccountDeletionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = request_account_deletion(
            request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return success_response(
            data=AccountDeletionRequestSerializer(req).data,
            message="Account deletion request submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )

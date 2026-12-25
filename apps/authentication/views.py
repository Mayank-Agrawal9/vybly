from django.apps import apps
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.services import get_activated_modes
from apps.authentication.models import OTPPurposeChoices
from apps.authentication.serializers import LogoutSerializer, SendOTPSerializer, VerifyOTPSerializer
from apps.authentication.services import issue_mobile_otp, verify_mobile_otp, issue_otp, verify_otp
from apps.common.responses import error_response, success_response


def _get_client_ip(request):
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _build_user_summary(user):
    profile_data = None
    selected_city = None

    if apps.is_installed("apps.profiles"):
        PersonalProfile = apps.get_model("profiles", "PersonalProfile")
        profile = PersonalProfile.objects.select_related("selected_city").filter(user=user).first()
        if profile:
            profile_data = {
                "id": str(profile.id),
                "full_name": profile.full_name,
                "username": profile.username,
                "profile_photo": profile.profile_photo.url if profile.profile_photo else None,
                "is_onboarding_completed": profile.is_onboarding_completed,
            }
            if profile.selected_city:
                selected_city = {
                    "id": str(profile.selected_city.id),
                    "name": profile.selected_city.name,
                    "slug": profile.selected_city.slug,
                }

    if selected_city is None and apps.is_installed("apps.cities"):
        UserSelectedCity = apps.get_model("cities", "UserSelectedCity")
        current_city = (
            UserSelectedCity.objects.select_related("city")
            .filter(user=user, is_current=True)
            .first()
        )
        if current_city:
            selected_city = {
                "id": str(current_city.city.id),
                "name": current_city.city.name,
                "slug": current_city.city.slug,
            }

    return {
        "id": str(user.id),
        "mobile_number": user.mobile_number,
        "is_mobile_verified": user.is_mobile_verified,
        "email": user.email,
        "is_email_verified": user.is_email_verified,
        "active_mode": user.active_mode,
        "activated_modes": get_activated_modes(user),
        "is_staff": user.is_staff,
        "profile": profile_data,
        "selected_city": selected_city,
    }


class SendOTPAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "otp_send"

    @extend_schema(
        request=SendOTPSerializer, summary="Send OTP to mobile number or email",
    )
    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        result = issue_otp(
            channel=data["channel"],
            mobile_number=data.get("mobile_number"),
            email=data.get("email"),
            purpose=data["purpose"],
            ip_address=_get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        return success_response(
            data=result,
            message="OTP sent successfully.",
            status_code=status.HTTP_200_OK,
        )


class ResendOTPAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "otp_send"

    @extend_schema(request=SendOTPSerializer, summary="Resend OTP respecting cooldown")
    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = issue_otp(
            channel=data["channel"],
            mobile_number=data.get("mobile_number"),
            email=data.get("email"),
            purpose=data["purpose"],
            ip_address=_get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return success_response(
            data=result,
            message="OTP resent successfully.",
            status_code=status.HTTP_200_OK,
        )


class VerifyOTPAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "otp_verify"

    @extend_schema(
        request=VerifyOTPSerializer,
        summary="Verify mobile or email OTP and issue JWT tokens",
    )
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        result = verify_otp(
            channel=data["channel"],
            mobile_number=data.get("mobile_number"),
            email=data.get("email"),
            otp_code=data["otp"],
            purpose=data["purpose"],
        )

        user = result["user"]

        return success_response(
            data={
                "is_new_user": result["is_new_user"],
                "user": _build_user_summary(user),
                "tokens": result["tokens"],
            },
            message=(
                "Account created and authenticated successfully."
                if result["is_new_user"]
                else "Login successful."
            ),
            status_code=status.HTTP_200_OK,
        )


class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        return success_response(
            data=response.data,
            message="Token refreshed successfully.",
            status_code=response.status_code,
        )


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, summary="Blacklist refresh token and log out")
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return error_response(
                message="Invalid or expired refresh token.",
                errors={"refresh": ["Invalid or expired refresh token."]},
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={}, message="Logout successful.")


class AuthMeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Retrieve authenticated user identity and active mode")
    def get(self, request):
        return success_response(
            data=_build_user_summary(request.user),
            message="Authenticated user retrieved successfully.",
        )

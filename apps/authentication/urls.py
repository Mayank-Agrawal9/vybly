from django.urls import path

from apps.authentication.views import (
    AuthMeAPIView,
    CustomTokenRefreshView,
    LogoutAPIView,
    ResendOTPAPIView,
    SendOTPAPIView,
    VerifyOTPAPIView,
)

urlpatterns = [
    path("send-otp/", SendOTPAPIView.as_view(), name="auth-send-otp"),
    path("resend-otp/", ResendOTPAPIView.as_view(), name="auth-resend-otp"),
    path("verify-otp/", VerifyOTPAPIView.as_view(), name="auth-verify-otp"),
    path("refresh/", CustomTokenRefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", LogoutAPIView.as_view(), name="auth-logout"),
    path("me/", AuthMeAPIView.as_view(), name="auth-me"),
]

from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.authentication.models import OTPVerification
from apps.authentication.services import issue_mobile_otp

User = get_user_model()


class MobileOTPAuthTests(APITestCase):
    @override_settings(DEBUG=True, EXPOSE_DEV_OTP=False)
    def test_send_otp_never_exposes_otp_when_flag_disabled(self):
        resp = self.client.post("/api/v1/auth/send-otp/", {"mobile_number": "9876543210"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["mobile_number"], "+919876543210")
        self.assertNotIn("dev_otp", resp.data["data"])

    def test_resend_cooldown_enforced(self):
        resp1 = self.client.post("/api/v1/auth/send-otp/", {"mobile_number": "+919876543211"})
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)

        resp2 = self.client.post("/api/v1/auth/resend-otp/", {"mobile_number": "9876543211"})
        self.assertEqual(resp2.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertFalse(resp2.data["success"])

    @override_settings(DEBUG=True, EXPOSE_DEV_OTP=True)
    def test_verify_otp_creates_single_account_for_normalized_mobile_and_rotates_jwt(self):
        send_resp = self.client.post("/api/v1/auth/send-otp/", {"mobile_number": "9876543212"})
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        otp = send_resp.data["data"]["dev_otp"]

        verify_resp = self.client.post(
            "/api/v1/auth/verify-otp/",
            {"mobile_number": "+91 98765-43212", "otp": otp},
        )
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(verify_resp.data["data"]["is_new_user"])
        self.assertEqual(verify_resp.data["data"]["user"]["active_mode"], AccountModeChoices.PERSONAL)
        self.assertEqual(verify_resp.data["data"]["user"]["activated_modes"], [AccountModeChoices.PERSONAL])

        access = verify_resp.data["data"]["tokens"]["access"]
        refresh = verify_resp.data["data"]["tokens"]["refresh"]

        # Verify /auth/me/
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_resp = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data["data"]["mobile_number"], "+919876543212")

        # Refresh token rotates
        refresh_resp = self.client.post("/api/v1/auth/refresh/", {"refresh": refresh})
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        new_refresh = refresh_resp.data["data"]["refresh"]
        self.assertNotEqual(new_refresh, refresh)

        # Logout blacklists refresh token
        logout_resp = self.client.post("/api/v1/auth/logout/", {"refresh": new_refresh})
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)
        reuse_resp = self.client.post("/api/v1/auth/refresh/", {"refresh": new_refresh})
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Re-login with different formatting uses same User (no duplicate account)
        OTPVerification.objects.all().delete()
        with patch("apps.authentication.services.generate_otp_code", return_value="654321"):
            issue_mobile_otp("+919876543212")
        verify_resp2 = self.client.post(
            "/api/v1/auth/verify-otp/",
            {"mobile_number": "09876543212", "otp": "654321"},
        )
        self.assertEqual(verify_resp2.status_code, status.HTTP_200_OK)
        self.assertFalse(verify_resp2.data["data"]["is_new_user"])
        self.assertEqual(User.objects.filter(mobile_number="+919876543212").count(), 1)

    @override_settings(OTP_MAX_ATTEMPTS=2)
    def test_otp_max_attempts_and_expiry(self):
        with patch("apps.authentication.services.generate_otp_code", return_value="111222"):
            issue_mobile_otp("+919876543213")

        r1 = self.client.post("/api/v1/auth/verify-otp/", {"mobile_number": "+919876543213", "otp": "000000"})
        self.assertEqual(r1.status_code, status.HTTP_400_BAD_REQUEST)
        r2 = self.client.post("/api/v1/auth/verify-otp/", {"mobile_number": "+919876543213", "otp": "000000"})
        self.assertEqual(r2.status_code, status.HTTP_400_BAD_REQUEST)
        # Even correct OTP fails after max attempts exceeded
        r3 = self.client.post("/api/v1/auth/verify-otp/", {"mobile_number": "+919876543213", "otp": "111222"})
        self.assertEqual(r3.status_code, status.HTTP_400_BAD_REQUEST)

        # Test expiry
        OTPVerification.objects.all().delete()
        with patch("apps.authentication.services.generate_otp_code", return_value="222333"):
            issue_mobile_otp("+919876543214")
        OTPVerification.objects.filter(mobile_number="+919876543214").update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        r_exp = self.client.post("/api/v1/auth/verify-otp/", {"mobile_number": "+919876543214", "otp": "222333"})
        self.assertEqual(r_exp.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(DEBUG=True, EXPOSE_DEV_OTP=True, CELERY_TASK_ALWAYS_EAGER=True)
    def test_email_otp_celery_task_and_auth_backend(self):
        with self.captureOnCommitCallbacks(execute=True):
            send_resp = self.client.post(
                "/api/v1/auth/send-otp/",
                {"channel": "email", "email": "IndoreUser@example.com"},
            )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        otp = send_resp.data["data"]["dev_otp"]
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(otp, mail.outbox[0].subject)
        self.assertIn(f"{otp[:3]} {otp[3:]}", mail.outbox[0].body)

        verify_resp = self.client.post(
            "/api/v1/auth/verify-otp/",
            {"channel": "email", "email": "indoreuser@example.com", "otp": otp},
        )
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_resp.data["data"]["user"]["email"], "indoreuser@example.com")
        self.assertTrue(verify_resp.data["data"]["user"]["is_email_verified"])

        # EmailOrMobileBackend works cleanly with authenticate()
        user = User.objects.get(email="indoreuser@example.com")
        user.set_password("StrongPass123!")
        user.save()
        self.assertEqual(authenticate(username="indoreuser@example.com", password="StrongPass123!"), user)

import json
import logging
import os
import urllib.request
from abc import ABC, abstractmethod

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class BaseOTPProvider(ABC):
    @abstractmethod
    def send_otp(self, mobile_number: str, otp: str, expiry_minutes: int) -> None:
        raise NotImplementedError


class DevelopmentOTPProvider(BaseOTPProvider):
    """
    Development OTP provider that logs OTP delivery instead of calling a paid SMS gateway.
    Never exposes OTP in production HTTP responses.
    """

    def send_otp(self, mobile_number: str, otp: str, expiry_minutes: int) -> None:
        logger.info(
            "[DEV OTP] Mobile=%s OTP=%s expires_in=%smin",
            mobile_number,
            otp,
            expiry_minutes,
        )


class WebhookSMSProvider(BaseOTPProvider):
    """
    Pluggable production SMS provider using an HTTP JSON webhook gateway.
    """

    def send_otp(self, mobile_number: str, otp: str, expiry_minutes: int) -> None:
        webhook_url = os.environ.get("SMS_WEBHOOK_URL", "").strip()
        api_key = os.environ.get("SMS_API_KEY", "").strip()
        sender_id = os.environ.get("SMS_SENDER_ID", "SHAHARVIBE").strip()

        if not webhook_url:
            raise RuntimeError("SMS_WEBHOOK_URL must be configured for production OTP delivery.")

        payload = json.dumps(
            {
                "to": mobile_number,
                "sender_id": sender_id,
                "message": f"Your ShaharVibe verification code is {otp}. Valid for {expiry_minutes} minutes.",
            }
        ).encode("utf-8")

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        req = urllib.request.Request(webhook_url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"SMS provider failed with HTTP {resp.status}")


def get_otp_provider() -> BaseOTPProvider:
    provider_path = getattr(
        settings,
        "OTP_PROVIDER",
        "apps.authentication.providers.DevelopmentOTPProvider",
    )
    provider_cls = import_string(provider_path)
    return provider_cls()

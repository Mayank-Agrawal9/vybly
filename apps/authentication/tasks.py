import logging
from celery import shared_task
from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.authentication.models import OTPVerification
from apps.authentication.providers import get_otp_provider
from django.conf import settings

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def send_otp_sms_task(self, mobile_number: str, otp: str, expiry_minutes: int):
    try:
        provider = get_otp_provider()
        provider.send_otp(mobile_number=mobile_number, otp=otp, expiry_minutes=expiry_minutes)
    except Exception as exc:
        logger.exception("Failed to deliver OTP to %s", mobile_number)
        raise self.retry(exc=exc)


# @shared_task
def send_otp_email_task(email, otp_code, expiry_minutes):
    otp_code = str(otp_code)

    context = {
        "otp_code": otp_code,
        "otp_display": f"{otp_code[:3]} {otp_code[3:]}" if len(otp_code) == 6 else otp_code,
        "expiry_minutes": expiry_minutes,
        # Public URL where the files from shaharvibe_email_assets.zip are hosted,
        # e.g. "https://cdn.shaharvibe.com/email/otp/" (must end with "/")
        # "assets_url": settings.EMAIL_ASSETS_URL,
        "assets_url": "/static/email/otp/",
        "social_instagram": getattr(settings, "SOCIAL_INSTAGRAM_URL", "#"),
        "social_youtube": getattr(settings, "SOCIAL_YOUTUBE_URL", "#"),
        "social_discord": getattr(settings, "SOCIAL_DISCORD_URL", "#"),
    }

    subject = f"{otp_code} is your ShaharVibe verification code"

    text_body = render_to_string("emails/otp_email.txt", context)
    html_body = render_to_string("emails/otp_verification.html", context)

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=f"ShaharVibe <{settings.DEFAULT_FROM_EMAIL}>",
        to=[email],
    )
    msg.attach_alternative(html_body, "text/html")
    return msg.send(fail_silently=False)


@shared_task
def cleanup_expired_otps_task():
    now = timezone.now()
    deleted_count, _ = OTPVerification.objects.filter(expires_at__lt=now).delete()
    return {"deleted_otps": deleted_count}

import logging
from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.authentication.models import OTPVerification
from apps.authentication.providers import get_otp_provider

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def send_otp_sms_task(self, mobile_number: str, otp: str, expiry_minutes: int):
    try:
        provider = get_otp_provider()
        provider.send_otp(mobile_number=mobile_number, otp=otp, expiry_minutes=expiry_minutes)
    except Exception as exc:
        logger.exception("Failed to deliver OTP to %s", mobile_number)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def send_otp_email_task(self, email: str, otp_code: str, expiry_minutes: int):
    otp_code = str(otp_code)
    assets_url = getattr(settings, "EMAIL_ASSETS_URL", "/static/email/otp/")
    if not assets_url.endswith("/"):
        assets_url = f"{assets_url}/"

    context = {
        "otp_code": otp_code,
        "otp_display": f"{otp_code[:3]} {otp_code[3:]}" if len(otp_code) == 6 else otp_code,
        "expiry_minutes": expiry_minutes,
        "assets_url": assets_url,
        "social_instagram": getattr(settings, "SOCIAL_INSTAGRAM_URL", "#"),
        "social_youtube": getattr(settings, "SOCIAL_YOUTUBE_URL", "#"),
        "social_discord": getattr(settings, "SOCIAL_DISCORD_URL", "#"),
    }

    subject = f"{otp_code} is your ShaharVibe verification code"
    text_body = render_to_string("emails/otp_email.txt", context)
    html_body = render_to_string("emails/otp_verification.html", context)
    from_email = settings.DEFAULT_FROM_EMAIL or "noreply@shaharvibe.in"

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=f"ShaharVibe <{from_email}>",
        to=[email],
    )
    msg.attach_alternative(html_body, "text/html")
    try:
        return msg.send(fail_silently=False)
    except Exception as exc:
        logger.exception("Failed to deliver email OTP to %s", email)
        raise self.retry(exc=exc)


@shared_task
def cleanup_expired_otps_task():
    now = timezone.now()
    deleted_count, _ = OTPVerification.objects.filter(expires_at__lt=now).delete()
    return {"deleted_otps": deleted_count}

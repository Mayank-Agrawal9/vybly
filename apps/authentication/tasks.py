import logging
from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from apps.authentication.models import OTPVerification
from apps.authentication.providers import get_otp_provider
from vybly import settings

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def send_otp_sms_task(self, mobile_number: str, otp: str, expiry_minutes: int):
    try:
        provider = get_otp_provider()
        provider.send_otp(mobile_number=mobile_number, otp=otp, expiry_minutes=expiry_minutes)
    except Exception as exc:
        logger.exception("Failed to deliver OTP to %s", mobile_number)
        raise self.retry(exc=exc)


@shared_task
def send_otp_email_task(email, otp_code, expiry_minutes):

    subject = "Your Verification OTP"

    message = f"""
    Hello,

    Your OTP for verification is: {otp_code}

    This OTP is valid for {expiry_minutes} minutes.

    Please do not share this OTP with anyone.

    Regards,
    Support Team
    """

    return send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )


@shared_task
def cleanup_expired_otps_task():
    now = timezone.now()
    deleted_count, _ = OTPVerification.objects.filter(expires_at__lt=now).delete()
    return {"deleted_otps": deleted_count}

import secrets
from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, Throttled, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.services import ensure_personal_mode
from apps.authentication.models import OTPPurposeChoices, OTPVerification, OTPChannelChoices
from apps.authentication.tasks import send_otp_sms_task, send_otp_email_task
from apps.common.validators import normalize_mobile_number

User = get_user_model()


def generate_otp_code() -> str:
    return str(secrets.randbelow(900000) + 100000)


def _get_cooldown_remaining(
    channel: str,
    identifier: str,
    purpose: str,
) -> int:

    cooldown_seconds = getattr(
        settings,
        "OTP_RESEND_COOLDOWN_SECONDS",
        60,
    )

    cutoff = timezone.now() - timedelta(seconds=cooldown_seconds)

    lookup = (
        {"mobile_number": identifier}
        if channel == OTPChannelChoices.MOBILE
        else {"email": identifier}
    )

    recent = (
        OTPVerification.objects.filter(
            channel=channel,
            purpose=purpose,
            created_at__gte=cutoff,
            **lookup,
        )
        .order_by("-created_at")
        .first()
    )

    if not recent:
        return 0

    elapsed = int(
        (timezone.now() - recent.created_at).total_seconds()
    )

    return max(cooldown_seconds - elapsed, 1)


@transaction.atomic
def issue_mobile_otp(
    mobile_number: str,
    purpose: str = OTPPurposeChoices.AUTH,
    ip_address: str = None,
    user_agent: str = None,
) -> dict:
    normalized = normalize_mobile_number(mobile_number)
    remaining = _get_cooldown_remaining(normalized, purpose)
    if remaining > 0:
        raise Throttled(
            wait=remaining,
            detail=f"Please wait {remaining} seconds before requesting another OTP.",
        )

    OTPVerification.objects.filter(
        mobile_number=normalized,
        purpose=purpose,
        is_active=True,
        is_verified=False,
    ).update(is_active=False)

    expiry_minutes = getattr(settings, "OTP_EXPIRY_MINUTES", 5)
    max_attempts = getattr(settings, "OTP_MAX_ATTEMPTS", 5)
    otp_code = generate_otp_code()
    print(otp_code, "otp_code")
    record = OTPVerification.objects.create(
        mobile_number=normalized,
        otp_hash=make_password(otp_code),
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=expiry_minutes),
        attempts=0,
        max_attempts=max_attempts,
        ip_address=ip_address,
        user_agent=user_agent or "",
    )

    transaction.on_commit(
        lambda: send_otp_sms_task.delay(normalized, otp_code, expiry_minutes)
    )

    response_data = {
        "mobile_number": normalized,
        "otp_id": str(record.id),
        "otp_code": otp_code,
        "expires_in_seconds": expiry_minutes * 60,
        "resend_cooldown_seconds": getattr(settings, "OTP_RESEND_COOLDOWN_SECONDS", 60),
    }

    # Strict guard: never expose OTP in production or when DEBUG is False
    if getattr(settings, "DEBUG", False) and getattr(settings, "EXPOSE_DEV_OTP", False):
        response_data["dev_otp"] = otp_code

    return response_data


@transaction.atomic
def issue_otp(
    channel: str,
    mobile_number: str = None,
    email: str = None,
    purpose: str = OTPPurposeChoices.AUTH,
    ip_address: str = None,
    user_agent: str = None,
) -> dict:

    if channel == OTPChannelChoices.MOBILE:
        identifier = normalize_mobile_number(mobile_number)
        lookup = {"mobile_number": identifier}

    elif channel == OTPChannelChoices.EMAIL:
        identifier = email.strip().lower()
        lookup = {"email": identifier}

    else:
        raise ValidationError("Invalid OTP channel.")

    cooldown = _get_cooldown_remaining(
        channel=channel, identifier=identifier, purpose=purpose,
    )

    if cooldown > 0:
        raise Throttled(
            wait=cooldown,
            detail=f"Please wait {cooldown} seconds before requesting another OTP.",
        )

    OTPVerification.objects.filter(
        channel=channel,
        purpose=purpose,
        is_active=True,
        is_verified=False,
        **lookup,
    ).update(is_active=False)

    expiry_minutes = getattr(settings, "OTP_EXPIRY_MINUTES", 5)
    max_attempts = getattr(settings, "OTP_MAX_ATTEMPTS", 5)

    otp_code = generate_otp_code()

    record = OTPVerification.objects.create(
        channel=channel,
        mobile_number=(
            identifier if channel == OTPChannelChoices.MOBILE else None
        ),
        email=(
            identifier if channel == OTPChannelChoices.EMAIL else None
        ),
        otp_hash=make_password(otp_code),
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=expiry_minutes),
        attempts=0,
        max_attempts=max_attempts,
        ip_address=ip_address,
        user_agent=user_agent or "",
    )

    if channel == OTPChannelChoices.MOBILE:
        transaction.on_commit(
            lambda: send_otp_sms_task.delay(
                identifier, otp_code, expiry_minutes,
            )
        )

    elif channel == OTPChannelChoices.EMAIL:
        transaction.on_commit(
            lambda: send_otp_email_task.delay(
                identifier, otp_code, expiry_minutes,
            )
        )

    return {
        "channel": channel,
        "mobile_number": identifier if channel == OTPChannelChoices.MOBILE else None,
        "email": identifier if channel == OTPChannelChoices.EMAIL else None,
        "otp_id": str(record.id),
        "expires_in_seconds": expiry_minutes * 60,
        "resend_cooldown_seconds": getattr(
            settings, "OTP_RESEND_COOLDOWN_SECONDS", 60,),
    }


def verify_mobile_otp(
    mobile_number: str,
    otp_code: str,
    purpose: str = OTPPurposeChoices.AUTH,
) -> dict:
    normalized = normalize_mobile_number(mobile_number)

    otp_record = (
        OTPVerification.objects.filter(
            mobile_number=normalized,
            purpose=purpose,
            is_active=True,
            is_verified=False,
        )
        .order_by("-created_at")
        .first()
    )

    if not otp_record:
        raise ValidationError({"otp": "OTP not found, already used, or expired."})

    now = timezone.now()
    if now > otp_record.expires_at:
        otp_record.is_active = False
        otp_record.save(update_fields=["is_active", "updated_at"])
        raise ValidationError({"otp": "OTP has expired. Please request a new OTP."})

    if otp_record.attempts >= otp_record.max_attempts:
        otp_record.is_active = False
        otp_record.save(update_fields=["is_active", "updated_at"])
        raise ValidationError({"otp": "Maximum OTP verification attempts exceeded."})

    if not check_password(otp_code, otp_record.otp_hash):
        otp_record.attempts += 1
        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.is_active = False
        otp_record.save(update_fields=["attempts", "is_active", "updated_at"])
        remaining = max(otp_record.max_attempts - otp_record.attempts, 0)
        raise ValidationError(
            {"otp": f"Invalid OTP. {remaining} attempt(s) remaining."}
        )

    with transaction.atomic():
        locked = OTPVerification.objects.select_for_update().get(pk=otp_record.pk)
        if not locked.is_active or locked.is_verified:
            raise ValidationError({"otp": "OTP has already been used."})

        locked.is_verified = True
        locked.verified_at = now
        locked.is_active = False
        locked.save(update_fields=["is_verified", "verified_at", "is_active", "updated_at"])

        user, created = User.objects.get_or_create(
            mobile_number=normalized,
            defaults={
                "is_mobile_verified": True,
                "is_active": True,
            },
        )

        if user.is_suspended or not user.is_active:
            raise AuthenticationFailed("This account is suspended or inactive.")

        if not user.is_mobile_verified:
            user.is_mobile_verified = True
            user.save(update_fields=["is_mobile_verified", "updated_at"])

        ensure_personal_mode(user)

        if apps.is_installed("apps.profiles"):
            PersonalProfile = apps.get_model("profiles", "PersonalProfile")
            PersonalProfile.objects.get_or_create(user=user)

    refresh = RefreshToken.for_user(user)
    return {
        "is_new_user": created,
        "user": user,
        "tokens": {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
    }


@transaction.atomic
def verify_otp(
    channel: str,
    otp_code: str,
    mobile_number: str = None,
    email: str = None,
    purpose: str = OTPPurposeChoices.AUTH,
) -> dict:

    if channel == OTPChannelChoices.MOBILE:
        identifier = normalize_mobile_number(mobile_number)
        lookup = {"mobile_number": identifier}

    elif channel == OTPChannelChoices.EMAIL:
        identifier = email.strip().lower()
        lookup = {"email": identifier}

    else:
        raise ValidationError("Invalid OTP channel.")

    otp_record = (
        OTPVerification.objects.select_for_update()
        .filter(
            channel=channel,
            purpose=purpose,
            is_active=True,
            is_verified=False,
            **lookup,
        )
        .order_by("-created_at")
        .first()
    )

    if not otp_record:
        raise ValidationError({
            "otp": "OTP not found, already used, or expired."
        })

    now = timezone.now()

    # Check expiration
    if now >= otp_record.expires_at:
        otp_record.is_active = False
        otp_record.save(update_fields=["is_active", "updated_at"])

        raise ValidationError({
            "otp": "OTP has expired. Please request a new OTP."
        })

    # Check maximum attempts
    if otp_record.attempts >= otp_record.max_attempts:
        otp_record.is_active = False
        otp_record.save(update_fields=["is_active", "updated_at"])

        raise ValidationError({
            "otp": "Maximum OTP verification attempts exceeded."
        })

    # Verify OTP
    if not check_password(otp_code, otp_record.otp_hash):

        otp_record.attempts += 1

        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.is_active = False

        otp_record.save(
            update_fields=[
                "attempts",
                "is_active",
                "updated_at",
            ]
        )

        remaining = max(
            otp_record.max_attempts - otp_record.attempts,
            0,
        )

        raise ValidationError({
            "otp": f"Invalid OTP. {remaining} attempt(s) remaining."
        })

    # Mark OTP verified
    otp_record.is_verified = True
    otp_record.verified_at = now
    otp_record.is_active = False

    otp_record.save(
        update_fields=[
            "is_verified",
            "verified_at",
            "is_active",
            "updated_at",
        ]
    )

    # Get or create user according to OTP channel
    if channel == OTPChannelChoices.MOBILE:

        user, created = User.objects.get_or_create(
            mobile_number=identifier,
            defaults={
                "is_mobile_verified": True,
                "is_active": True,
            },
        )

        if not user.is_mobile_verified:
            user.is_mobile_verified = True
            user.save(
                update_fields=[
                    "is_mobile_verified",
                    "updated_at",
                ]
            )

    else:

        user, created = User.objects.get_or_create(
            email=identifier,
            defaults={
                "is_email_verified": True,
                "is_active": True,
            },
        )

        if not user.is_email_verified:
            user.is_email_verified = True
            user.save(
                update_fields=[
                    "is_email_verified",
                    "updated_at",
                ]
            )

    # Account status check
    if user.is_suspended or not user.is_active:
        raise AuthenticationFailed(
            "This account is suspended or inactive."
        )

    # Ensure personal mode
    ensure_personal_mode(user)

    # Create personal profile
    if apps.is_installed("apps.profiles"):
        PersonalProfile = apps.get_model(
            "profiles",
            "PersonalProfile",
        )

        PersonalProfile.objects.get_or_create(user=user)

    # Generate JWT tokens
    refresh = RefreshToken.for_user(user)

    return {
        "is_new_user": created,
        "user": user,
        "tokens": {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
    }
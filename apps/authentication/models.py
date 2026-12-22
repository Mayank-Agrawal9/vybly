from django.db import models

from apps.common.models import UUIDTimeStampedModel


class OTPPurposeChoices(models.TextChoices):
    AUTH = "auth", "Signup or Login"
    LOGIN = "login", "Login"
    SIGNUP = "signup", "Signup"
    VERIFY = "verify", "Phone Verification"


class OTPChannelChoices(models.TextChoices):
    MOBILE = "mobile", "Mobile"
    EMAIL = "email", "Email"


class OTPVerification(UUIDTimeStampedModel):
    """
    Stores hashed mobile OTP codes with expiry, attempt tracking, and audit metadata.
    """

    mobile_number = models.CharField(max_length=20, null=True, blank=True, db_index=True)
    otp_hash = models.CharField(max_length=255)
    purpose = models.CharField(
        max_length=20,
        choices=OTPPurposeChoices.choices,
        default=OTPPurposeChoices.AUTH,
    )
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    channel = models.CharField(
        max_length=10, choices=OTPChannelChoices.choices, default=OTPChannelChoices.MOBILE,
    )
    email = models.EmailField(
        null=True, blank=True, db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["mobile_number", "purpose", "is_active", "channel"]),
            models.Index(fields=["email", "purpose", "is_active", "channel"]),
            models.Index(fields=["expires_at", "is_active", "channel"]),
        ]

    def __str__(self):
        return f"OTP({self.mobile_number if self.mobile_number else self.email}, {self.purpose}, active={self.is_active})"

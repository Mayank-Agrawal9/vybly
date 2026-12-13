from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.common.models import UUIDTimeStampedModel
from apps.common.validators import normalize_mobile_number


class AccountModeChoices(models.TextChoices):
    PERSONAL = "personal", "Personal"
    CREATOR = "creator", "Creator"
    BUSINESS = "business", "Business"


class DeletionStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, mobile_number, password=None, **extra_fields):
        normalized = normalize_mobile_number(mobile_number)
        user = self.model(mobile_number=normalized, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, mobile_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(mobile_number, password, **extra_fields)

    def create_superuser(self, mobile_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_mobile_verified", True)
        if not extra_fields.get("is_staff"):
            raise ValueError("Superuser must have is_staff=True.")
        if not extra_fields.get("is_superuser"):
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(mobile_number, password, **extra_fields)


class User(UUIDTimeStampedModel, AbstractBaseUser, PermissionsMixin):
    """
    Single identity model authenticated by normalized E.164 mobile number.
    Supports switching between Personal, Creator, and Business modes without
    separate login credentials.
    """

    mobile_number = models.CharField(max_length=20, unique=True, null=True, blank=True,)
    is_mobile_verified = models.BooleanField(default=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    is_email_verified = models.BooleanField(default=False)
    active_mode = models.CharField(
        max_length=20,
        choices=AccountModeChoices.choices,
        default=AccountModeChoices.PERSONAL,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False, db_index=True)
    suspended_reason = models.TextField(blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "mobile_number"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["mobile_number", "is_active"]),
            models.Index(fields=["active_mode", "is_suspended"]),
        ]

    def __str__(self):
        return self.mobile_number if self.mobile_number else self.email

    def suspend(self, reason=""):
        self.is_suspended = True
        self.suspended_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["is_suspended", "suspended_reason", "suspended_at", "updated_at"])

    def unsuspend(self):
        self.is_suspended = False
        self.suspended_reason = ""
        self.suspended_at = None
        self.save(update_fields=["is_suspended", "suspended_reason", "suspended_at", "updated_at"])


class UserAccountMode(UUIDTimeStampedModel):
    """
    Tracks which account modes (Personal, Creator, Business) are activated for a user.
    Personal mode is activated by default for every account.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="account_modes")
    mode = models.CharField(max_length=20, choices=AccountModeChoices.choices)
    is_active = models.BooleanField(default=True)
    activated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "mode"], name="unique_user_account_mode"),
        ]
        indexes = [
            models.Index(fields=["user", "mode", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user.mobile_number} - {self.mode}"


class AccountDeletionRequest(UUIDTimeStampedModel):
    """
    Stores user-submitted account deletion requests for review and processing.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="deletion_requests")
    reason = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=DeletionStatusChoices.choices,
        default=DeletionStatusChoices.PENDING,
        db_index=True,
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self):
        return f"DeletionRequest({self.user.mobile_number} - {self.status})"

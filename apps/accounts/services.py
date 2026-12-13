from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import AccountDeletionRequest, AccountModeChoices, DeletionStatusChoices, UserAccountMode


def ensure_personal_mode(user):
    mode_obj, _ = UserAccountMode.objects.get_or_create(
        user=user,
        mode=AccountModeChoices.PERSONAL,
        defaults={"is_active": True},
    )
    if not mode_obj.is_active:
        mode_obj.is_active = True
        mode_obj.save(update_fields=["is_active", "updated_at"])
    return mode_obj


def has_creator_setup(user):
    if not apps.is_installed("apps.creators"):
        return False
    CreatorProfile = apps.get_model("creators", "CreatorProfile")
    return CreatorProfile.objects.filter(user=user).exists()


def has_business_setup(user):
    if not apps.is_installed("apps.businesses"):
        return False
    BusinessMember = apps.get_model("businesses", "BusinessMember")
    return BusinessMember.objects.filter(user=user, is_active=True).exists()


def get_mode_eligibility(user):
    return {
        AccountModeChoices.PERSONAL: True,
        AccountModeChoices.CREATOR: has_creator_setup(user),
        AccountModeChoices.BUSINESS: has_business_setup(user),
    }


def get_activated_modes(user):
    ensure_personal_mode(user)
    return list(
        UserAccountMode.objects.filter(user=user, is_active=True).values_list("mode", flat=True)
    )


@transaction.atomic
def activate_mode(user, mode, switch=False):
    if mode not in AccountModeChoices.values:
        raise ValidationError({"mode": "Invalid account mode."})

    if mode == AccountModeChoices.CREATOR and not has_creator_setup(user):
        raise ValidationError(
            {"mode": "Creator profile setup is required before activating Creator mode."}
        )
    if mode == AccountModeChoices.BUSINESS and not has_business_setup(user):
        raise ValidationError(
            {"mode": "You must create or join a business page before activating Business mode."}
        )

    mode_obj, _ = UserAccountMode.objects.get_or_create(
        user=user,
        mode=mode,
        defaults={"is_active": True},
    )
    if not mode_obj.is_active:
        mode_obj.is_active = True
        mode_obj.save(update_fields=["is_active", "updated_at"])

    if switch and user.active_mode != mode:
        user.active_mode = mode
        user.save(update_fields=["active_mode", "updated_at"])

    return mode_obj


@transaction.atomic
def switch_mode(user, mode):
    if mode not in AccountModeChoices.values:
        raise ValidationError({"mode": "Invalid account mode."})

    if mode == AccountModeChoices.PERSONAL:
        ensure_personal_mode(user)
    else:
        is_activated = UserAccountMode.objects.filter(
            user=user, mode=mode, is_active=True
        ).exists()
        if not is_activated:
            raise ValidationError({"mode": f"{mode.title()} mode is not activated for this account."})

        if mode == AccountModeChoices.CREATOR and not has_creator_setup(user):
            raise ValidationError({"mode": "Creator profile setup is required for Creator mode."})
        if mode == AccountModeChoices.BUSINESS and not has_business_setup(user):
            raise ValidationError({"mode": "Active business membership is required for Business mode."})

    if user.active_mode != mode:
        user.active_mode = mode
        user.save(update_fields=["active_mode", "updated_at"])
    return user


def request_account_deletion(user, reason=""):
    existing = AccountDeletionRequest.objects.filter(
        user=user,
        status__in=[DeletionStatusChoices.PENDING, DeletionStatusChoices.PROCESSING],
    ).first()
    if existing:
        raise ValidationError({"detail": "An active account deletion request already exists."})
    return AccountDeletionRequest.objects.create(user=user, reason=reason)

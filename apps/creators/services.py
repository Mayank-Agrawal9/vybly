from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import activate_mode
from apps.cities.services import get_user_current_city
from apps.creators.models import (
    CreatorAvailability,
    CreatorCategoryRelation,
    CreatorProfile,
    CreatorProfileView,
)


@transaction.atomic
def activate_creator_profile(user, validated_data: dict) -> CreatorProfile:
    categories = validated_data.pop("categories", [])
    availability_data = validated_data.pop("availability", None)
    city = validated_data.pop("city", None) or get_user_current_city(user)
    if not city:
        raise ValidationError({"city": "Please select a city before activating Creator mode."})

    profile, _ = CreatorProfile.objects.update_or_create(
        user=user,
        defaults={"city": city, **validated_data},
    )

    if categories:
        CreatorCategoryRelation.objects.filter(creator=profile).delete()
        CreatorCategoryRelation.objects.bulk_create(
            [CreatorCategoryRelation(creator=profile, category=cat) for cat in categories]
        )

    avail_defaults = availability_data or {"is_available_for_collaborations": True}
    CreatorAvailability.objects.update_or_create(creator=profile, defaults=avail_defaults)

    activate_mode(user, AccountModeChoices.CREATOR, switch=True)
    return profile


@transaction.atomic
def update_creator_profile(profile: CreatorProfile, validated_data: dict) -> CreatorProfile:
    categories = validated_data.pop("categories", None)
    availability_data = validated_data.pop("availability", None)

    for attr, value in validated_data.items():
        setattr(profile, attr, value)
    profile.save()

    if categories is not None:
        CreatorCategoryRelation.objects.filter(creator=profile).delete()
        CreatorCategoryRelation.objects.bulk_create(
            [CreatorCategoryRelation(creator=profile, category=cat) for cat in categories]
        )

    if availability_data is not None:
        CreatorAvailability.objects.update_or_create(creator=profile, defaults=availability_data)

    return profile


def record_creator_profile_view(creator: CreatorProfile, viewer=None):
    CreatorProfileView.objects.create(
        creator=creator,
        viewer=viewer if (viewer and viewer.is_authenticated) else None,
    )

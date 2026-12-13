from django.apps import apps
from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.cities.models import City, UserSelectedCity


def get_user_current_city(user):
    if not user or not user.is_authenticated:
        return None
    record = (
        UserSelectedCity.objects.select_related("city", "city__state", "city__country")
        .filter(user=user, is_current=True, city__is_active=True)
        .first()
    )
    if record:
        return record.city

    if apps.is_installed("apps.profiles"):
        PersonalProfile = apps.get_model("profiles", "PersonalProfile")
        profile = PersonalProfile.objects.select_related("selected_city").filter(user=user).first()
        if profile and profile.selected_city and profile.selected_city.is_active:
            return profile.selected_city
    return None


@transaction.atomic
def change_user_city(user, city: City) -> UserSelectedCity:
    if not city.is_active:
        raise ValidationError({"city": "This city is currently inactive."})

    UserSelectedCity.objects.filter(user=user, is_current=True).update(is_current=False)
    selection = UserSelectedCity.objects.create(user=user, city=city, is_current=True)

    if apps.is_installed("apps.profiles"):
        PersonalProfile = apps.get_model("profiles", "PersonalProfile")
        profile, _ = PersonalProfile.objects.get_or_create(user=user)
        if profile.selected_city_id != city.id:
            profile.selected_city = city
            profile.save(update_fields=["selected_city", "updated_at"])

    return selection

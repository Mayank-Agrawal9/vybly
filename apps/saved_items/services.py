from django.apps import apps
from rest_framework.exceptions import ValidationError

from apps.businesses.models import Business
from apps.common.models import PublicationStatusChoices
from apps.community.models import Post, PostModerationStatusChoices
from apps.creators.models import CreatorProfile
from apps.places.models import Place
from apps.saved_items.models import SavedItem, SavedItemTypeChoices


def _resolve_target(item_type: str, item_id):
    if item_type == SavedItemTypeChoices.PLACE:
        obj = Place.objects.filter(id=item_id, publication_status=PublicationStatusChoices.PUBLISHED).first()
        return "place", obj
    if item_type == SavedItemTypeChoices.BUSINESS:
        obj = Business.objects.filter(id=item_id, publication_status=PublicationStatusChoices.PUBLISHED).first()
        return "business", obj
    if item_type == SavedItemTypeChoices.CREATOR:
        obj = CreatorProfile.objects.filter(id=item_id, publication_status=PublicationStatusChoices.PUBLISHED).first()
        return "creator", obj
    if item_type == SavedItemTypeChoices.POST:
        obj = Post.objects.filter(id=item_id, moderation_status=PostModerationStatusChoices.PUBLISHED).first()
        return "post", obj
    if item_type == SavedItemTypeChoices.EVENT and apps.is_installed("apps.events"):
        Event = apps.get_model("events", "Event")
        obj = Event.objects.filter(id=item_id, publication_status=PublicationStatusChoices.PUBLISHED).first()
        return "event", obj
    if item_type == SavedItemTypeChoices.PLAN and apps.is_installed("apps.plans"):
        Plan = apps.get_model("plans", "Plan")
        obj = Plan.objects.filter(id=item_id).exclude(status="cancelled").first()
        return "plan", obj
    raise ValidationError({"item_type": f"Unsupported or unavailable item_type: {item_type}"})


def save_entity(user, item_type: str, obj):
    field_map = {
        SavedItemTypeChoices.PLACE: "place",
        SavedItemTypeChoices.BUSINESS: "business",
        SavedItemTypeChoices.CREATOR: "creator",
        SavedItemTypeChoices.POST: "post",
        SavedItemTypeChoices.EVENT: "event",
        SavedItemTypeChoices.PLAN: "plan",
    }
    fk_field = field_map.get(item_type)
    if not fk_field:
        raise ValidationError({"item_type": "Invalid item_type."})
    return SavedItem.objects.get_or_create(
        user=user,
        item_type=item_type,
        **{fk_field: obj},
    )


def save_item_by_id(user, item_type: str, item_id):
    fk_field, obj = _resolve_target(item_type, item_id)
    if not obj:
        raise ValidationError({"item_id": f"{item_type.title()} not found or not available."})
    if SavedItem.objects.filter(user=user, **{fk_field: obj}).exists():
        raise ValidationError({"detail": f"This {item_type} is already saved."})
    return SavedItem.objects.create(user=user, item_type=item_type, **{fk_field: obj})


def unsave_entity(user, item_type: str, obj) -> bool:
    deleted, _ = SavedItem.objects.filter(user=user, item_type=item_type, **{item_type: obj}).delete()
    return deleted > 0

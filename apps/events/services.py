from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.businesses.permissions import get_business_membership
from apps.common.models import PublicationStatusChoices
from apps.events.models import Event, EventOrganizer, EventRSVP, RSVPStatusChoices


def _generate_event_slug(title: str) -> str:
    base = slugify(title) or "event"
    slug = base
    counter = 1
    while Event.objects.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


@transaction.atomic
def create_event(user, validated_data: dict, business=None) -> Event:
    if validated_data["end_datetime"] <= validated_data["start_datetime"]:
        raise ValidationError({"end_datetime": "End time must be after start time."})

    if not validated_data.get("slug"):
        validated_data["slug"] = _generate_event_slug(validated_data["title"])

    event = Event.objects.create(
        created_by=user,
        business=business or validated_data.get("business"),
        **validated_data,
    )

    EventOrganizer.objects.create(
        event=event,
        user=user,
        business=event.business,
        name=event.business.name if event.business else (getattr(getattr(user, "personal_profile", None), "full_name", "") or user.mobile_number),
        role="Primary Organizer",
    )
    return event


def create_business_event(user, business, validated_data: dict) -> Event:
    return create_event(user, validated_data, business=business)


def can_manage_event(user, event: Event) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or event.created_by_id == user.id:
        return True
    if event.business and get_business_membership(user, event.business):
        return True
    return False


@transaction.atomic
def rsvp_to_event(user, event_id, target_status: str) -> EventRSVP:
    if target_status not in RSVPStatusChoices.values:
        raise ValidationError({"status": "Invalid RSVP status."})

    event = Event.objects.select_for_update().filter(id=event_id).first()
    if not event:
        raise ValidationError({"event": "Event not found."})

    if event.publication_status != PublicationStatusChoices.PUBLISHED:
        raise ValidationError({"event": "Cannot RSVP to an unpublished event."})

    if event.end_datetime < timezone.now():
        raise ValidationError({"event": "Cannot RSVP to a past event."})

    existing = EventRSVP.objects.filter(event=event, user=user).first()

    if target_status == RSVPStatusChoices.GOING and event.capacity is not None:
        current_going = EventRSVP.objects.filter(
            event=event, status=RSVPStatusChoices.GOING
        ).exclude(user=user).count()
        if current_going >= event.capacity:
            raise ValidationError({"event": "This event has reached its capacity."})

    if existing:
        existing.status = target_status
        existing.save(update_fields=["status", "updated_at"])
        return existing

    return EventRSVP.objects.create(event=event, user=user, status=target_status)


@transaction.atomic
def cancel_event_rsvp(user, event: Event) -> EventRSVP:
    rsvp = EventRSVP.objects.filter(event=event, user=user).first()
    if not rsvp:
        raise ValidationError({"rsvp": "No active RSVP found for this event."})
    rsvp.status = RSVPStatusChoices.CANCELLED
    rsvp.save(update_fields=["status", "updated_at"])
    return rsvp

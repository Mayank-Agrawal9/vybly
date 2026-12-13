from django.db.models import Q

from apps.common.models import PublicationStatusChoices
from apps.places.models import Place


def get_visible_places_queryset(user=None):
    qs = Place.objects.select_related("category", "city", "city__state").prefetch_related(
        "gallery",
        "opening_hours",
        "business_relations__business",
    )
    if user and user.is_authenticated and (
        user.is_staff or user.groups.filter(name="place_contributors").exists()
    ):
        return qs
    return qs.filter(publication_status=PublicationStatusChoices.PUBLISHED, city__is_active=True)


def get_trending_places_queryset(city=None):
    qs = get_visible_places_queryset().filter(
        publication_status=PublicationStatusChoices.PUBLISHED,
        is_trending=True,
    )
    if city:
        qs = qs.filter(city=city)
    return qs


def get_related_places_queryset(place: Place):
    return (
        get_visible_places_queryset()
        .filter(city=place.city)
        .filter(Q(category=place.category) | Q(area__iexact=place.area))
        .exclude(id=place.id)
        .distinct()
    )

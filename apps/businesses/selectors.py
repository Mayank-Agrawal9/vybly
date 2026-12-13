import uuid
from django.db.models import Count, Q

from apps.businesses.models import Business
from apps.common.models import PublicationStatusChoices


def get_visible_businesses_queryset(user=None, mine=False):
    qs = (
        Business.objects.select_related("category", "city", "city__state", "owner", "page_settings")
        .prefetch_related("gallery", "opening_hours", "social_links__platform")
        .annotate(followers_count=Count("followers", distinct=True))
    )
    if mine and user and user.is_authenticated:
        return qs.filter(members__user=user, members__is_active=True).distinct()

    if user and user.is_authenticated:
        if user.is_staff:
            return qs
        return qs.filter(
            Q(publication_status=PublicationStatusChoices.PUBLISHED, city__is_active=True)
            | Q(members__user=user, members__is_active=True)
        ).distinct()

    return qs.filter(publication_status=PublicationStatusChoices.PUBLISHED, city__is_active=True)


def get_business_by_identifier(identifier: str, queryset=None):
    qs = queryset if queryset is not None else Business.objects.all()
    try:
        uid = uuid.UUID(str(identifier))
        return qs.filter(id=uid).first()
    except (ValueError, TypeError):
        return qs.filter(slug=identifier).first()

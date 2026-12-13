from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile


def get_public_creators_queryset():
    return (
        CreatorProfile.objects.select_related(
            "user",
            "user__personal_profile",
            "city",
            "city__state",
            "availability",
        )
        .prefetch_related("categories", "portfolio_items", "social_links__platform")
        .filter(
            publication_status=PublicationStatusChoices.PUBLISHED,
            user__is_active=True,
            user__is_suspended=False,
            city__is_active=True,
        )
        .distinct()
    )

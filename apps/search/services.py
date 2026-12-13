from django.apps import apps
from django.db.models import Count

from apps.businesses.models import Business
from apps.businesses.serializers import BusinessListSerializer
from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile
from apps.creators.serializers import CreatorListSerializer
from apps.discovery.selectors import get_blocked_user_ids
from apps.discovery.services import resolve_city_context
from apps.places.models import Place
from apps.places.serializers import PlaceListSerializer
from apps.profiles.models import PersonalProfile, ProfileVisibilityChoices
from apps.profiles.serializers import PublicPersonalProfileSerializer
from apps.search.backends import get_search_backend
from apps.search.models import RecentSearch


def perform_global_search(request, query: str, entity_type: str = None, city_slug: str = None, limit: int = 10):
    user = request.user
    city = resolve_city_context(user, city_slug=city_slug)
    backend = get_search_backend()
    blocked_ids = get_blocked_user_ids(user)

    if user and user.is_authenticated and query:
        RecentSearch.objects.create(user=user, query=query[:200], city=city)

    target_types = (
        {entity_type}
        if entity_type in {"people", "places", "businesses", "creators", "events", "posts"}
        else {"people", "places", "businesses", "creators", "events", "posts"}
    )

    results = {}

    if "people" in target_types:
        qs = PersonalProfile.objects.select_related("user", "selected_city").filter(
            user__is_active=True,
            user__is_suspended=False,
            username__isnull=False,
            profile_visibility=ProfileVisibilityChoices.PUBLIC,
        )
        if city:
            qs = qs.filter(selected_city=city)
        if blocked_ids:
            qs = qs.exclude(user_id__in=blocked_ids)
        qs = backend.filter_queryset(qs, query, ["full_name", "username", "bio", "area"])
        results["people"] = PublicPersonalProfileSerializer(qs[:limit], many=True).data

    if "places" in target_types:
        qs = Place.objects.select_related("category", "city").filter(
            publication_status=PublicationStatusChoices.PUBLISHED,
            city__is_active=True,
        )
        if city:
            qs = qs.filter(city=city)
        qs = backend.filter_queryset(qs, query, ["name", "description", "area", "category__name"])
        results["places"] = PlaceListSerializer(qs[:limit], many=True).data

    if "businesses" in target_types:
        qs = (
            Business.objects.select_related("category", "city")
            .annotate(followers_count=Count("followers", distinct=True))
            .filter(
                publication_status=PublicationStatusChoices.PUBLISHED,
                city__is_active=True,
            )
        )
        if city:
            qs = qs.filter(city=city)
        qs = backend.filter_queryset(qs, query, ["name", "description", "area", "category__name"])
        results["businesses"] = BusinessListSerializer(qs[:limit], many=True).data

    if "creators" in target_types:
        qs = (
            CreatorProfile.objects.select_related("user", "user__personal_profile", "city", "availability")
            .prefetch_related("categories")
            .filter(
                publication_status=PublicationStatusChoices.PUBLISHED,
                user__is_active=True,
                user__is_suspended=False,
                city__is_active=True,
            )
        )
        if city:
            qs = qs.filter(city=city)
        if blocked_ids:
            qs = qs.exclude(user_id__in=blocked_ids)
        qs = backend.filter_queryset(qs, query, ["display_name", "bio", "collaboration_interests", "categories__name"])
        results["creators"] = CreatorListSerializer(qs.distinct()[:limit], many=True).data

    if "events" in target_types:
        if apps.is_installed("apps.events"):
            Event = apps.get_model("events", "Event")
            from apps.events.serializers import EventListSerializer

            qs = Event.objects.select_related("category", "city", "place").filter(
                publication_status=PublicationStatusChoices.PUBLISHED,
                city__is_active=True,
            )
            if city:
                qs = qs.filter(city=city)
            qs = backend.filter_queryset(qs, query, ["title", "description", "venue", "category__name"])
            results["events"] = EventListSerializer(qs[:limit], many=True).data
        else:
            results["events"] = []

    if "posts" in target_types:
        if apps.is_installed("apps.community"):
            Post = apps.get_model("community", "Post")
            from apps.community.serializers import PostListSerializer

            qs = Post.objects.select_related("author", "author__personal_profile", "city", "category").filter(
                moderation_status="published",
            )
            if city:
                qs = qs.filter(city=city)
            if blocked_ids:
                qs = qs.exclude(author_id__in=blocked_ids)
            qs = backend.filter_queryset(qs, query, ["title", "content", "category__name"])
            results["posts"] = PostListSerializer(qs[:limit], many=True, context={"request": request}).data
        else:
            results["posts"] = []

    return {"city": city.slug if city else None, "query": query, "results": results}

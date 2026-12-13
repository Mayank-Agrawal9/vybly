from django.apps import apps
from django.utils import timezone

from apps.businesses.serializers import BusinessListSerializer, BusinessOfferSerializer
from apps.cities.models import City
from apps.cities.serializers import CityListSerializer
from apps.cities.services import get_user_current_city
from apps.creators.serializers import CreatorListSerializer
from apps.discovery.selectors import (
    get_available_offers_section,
    get_city_news_section,
    get_community_posts_section,
    get_daily_vibe_poll_section,
    get_local_creators_section,
    get_popular_businesses_section,
    get_suggested_people_section,
    get_trending_places_section,
    get_upcoming_events_section,
    get_weekend_plans_section,
)
from apps.places.serializers import PlaceListSerializer
from apps.profiles.serializers import PublicPersonalProfileSerializer


def resolve_city_context(user, city_slug: str = None):
    if city_slug:
        city = City.objects.select_related("state", "country").filter(
            slug__iexact=city_slug,
            is_active=True,
        ).first()
        if city:
            return city
    if user and user.is_authenticated:
        city = get_user_current_city(user)
        if city:
            return city
    return (
        City.objects.select_related("state", "country")
        .filter(is_active=True, is_featured=True)
        .order_by("display_order", "name")
        .first()
    )


def build_city_greeting(city, user) -> str:
    city_name = city.name if city else "your city"
    hour = timezone.localtime().hour
    if hour < 12:
        part = "Good morning"
    elif hour < 17:
        part = "Good afternoon"
    else:
        part = "Good evening"

    name = ""
    if user and user.is_authenticated:
        profile = getattr(user, "personal_profile", None)
        if profile and profile.full_name:
            name = f", {profile.full_name.split()[0]}"
    return f"{part}{name}! Here is what's happening in {city_name}."


def _serialize_events(events):
    if not events or not apps.is_installed("apps.events"):
        return []
    from apps.events.serializers import EventListSerializer

    return EventListSerializer(events, many=True).data


def _serialize_posts(posts, request):
    if not posts or not apps.is_installed("apps.community"):
        return []
    from apps.community.serializers import PostListSerializer

    return PostListSerializer(posts, many=True, context={"request": request}).data


def _serialize_poll(poll, request):
    if not poll or not apps.is_installed("apps.polls"):
        return None
    from apps.polls.serializers import PollSerializer

    return PollSerializer(poll, context={"request": request}).data


def _serialize_plans(plans):
    if not plans or not apps.is_installed("apps.plans"):
        return []
    from apps.plans.serializers import PlanListSerializer

    return PlanListSerializer(plans, many=True).data


def build_home_dashboard(request, city_slug: str = None, limit: int = 5) -> dict:
    user = request.user
    city = resolve_city_context(user, city_slug=city_slug)

    trending_places = get_trending_places_section(city, limit)
    popular_businesses = get_popular_businesses_section(city, limit)
    upcoming_events = get_upcoming_events_section(city, limit)
    local_creators = get_local_creators_section(city, user, limit)
    city_news = get_city_news_section(city, limit)
    community_posts = get_community_posts_section(city, user, limit)
    suggested_people = get_suggested_people_section(city, user, limit)
    available_offers = get_available_offers_section(city, limit)
    daily_poll = get_daily_vibe_poll_section(city)
    weekend_plans = get_weekend_plans_section(city, user, limit)

    serialized_events = _serialize_events(upcoming_events)
    serialized_plans = _serialize_plans(weekend_plans)
    serialized_news = _serialize_posts(city_news, request)

    # Happening around the city aggregates lightweight highlights from separate section queries
    happening = []
    for item in serialized_events[:2]:
        happening.append({"kind": "event", "item": item})
    for item in serialized_plans[:2]:
        happening.append({"kind": "plan", "item": item})
    for item in serialized_news[:2]:
        happening.append({"kind": "city_news", "item": item})

    return {
        "city_greeting": build_city_greeting(city, user),
        "selected_city": CityListSerializer(city).data if city else None,
        "happening_around_the_city": happening,
        "trending_places": PlaceListSerializer(trending_places, many=True).data,
        "popular_businesses": BusinessListSerializer(popular_businesses, many=True).data,
        "upcoming_events": serialized_events,
        "local_creators": CreatorListSerializer(local_creators, many=True).data,
        "city_news": serialized_news,
        "community_posts": _serialize_posts(community_posts, request),
        "suggested_people": PublicPersonalProfileSerializer(suggested_people, many=True).data,
        "available_offers": BusinessOfferSerializer(available_offers, many=True).data,
        "daily_vibe_poll": _serialize_poll(daily_poll, request),
        "weekend_plans": serialized_plans,
    }

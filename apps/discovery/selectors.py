from datetime import timedelta

from django.apps import apps
from django.db.models import Count, Q
from django.utils import timezone

from apps.businesses.models import Business, BusinessOffer
from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile
from apps.places.models import Place
from apps.profiles.models import PersonalProfile, ProfileVisibilityChoices


def get_blocked_user_ids(user) -> set:
    if not user or not user.is_authenticated or not apps.is_installed("apps.moderation"):
        return set()
    UserBlock = apps.get_model("moderation", "UserBlock")
    blocked_by_me = set(UserBlock.objects.filter(blocker=user).values_list("blocked_id", flat=True))
    blocked_me = set(UserBlock.objects.filter(blocked=user).values_list("blocker_id", flat=True))
    return blocked_by_me | blocked_me


def get_muted_user_ids(user) -> set:
    if not user or not user.is_authenticated or not apps.is_installed("apps.moderation"):
        return set()
    UserMute = apps.get_model("moderation", "UserMute")
    return set(UserMute.objects.filter(muter=user).values_list("muted_id", flat=True))


def get_visibility_settings(user):
    if not user or not user.is_authenticated or not apps.is_installed("apps.moderation"):
        return None
    ContentVisibilitySettings = apps.get_model("moderation", "ContentVisibilitySettings")
    return ContentVisibilitySettings.objects.filter(user=user).first()


def apply_post_visibility_filters(qs, user):
    blocked_ids = get_blocked_user_ids(user)
    if blocked_ids:
        qs = qs.exclude(author_id__in=blocked_ids)

    vis = get_visibility_settings(user)
    if vis is None or vis.hide_muted_users_posts:
        muted_ids = get_muted_user_ids(user)
        if muted_ids:
            qs = qs.exclude(author_id__in=muted_ids)

    if vis is not None:
        if vis.hide_promotional_posts:
            qs = qs.exclude(is_promotional=True)
        for keyword in (vis.restricted_keywords or []):
            kw = str(keyword).strip()
            if kw:
                qs = qs.exclude(Q(title__icontains=kw) | Q(content__icontains=kw))
    return qs


def get_trending_places_section(city, limit: int):
    qs = Place.objects.select_related("category", "city").filter(
        publication_status=PublicationStatusChoices.PUBLISHED,
        city__is_active=True,
    )
    if city:
        qs = qs.filter(city=city)
    return list(qs.order_by("-is_trending", "-is_featured", "-created_at")[:limit])


def get_popular_businesses_section(city, limit: int):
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
    return list(qs.order_by("-followers_count", "-published_at")[:limit])


def get_local_creators_section(city, user, limit: int):
    blocked_ids = get_blocked_user_ids(user)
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
    return list(qs.order_by("-is_featured", "-created_at")[:limit])


def get_available_offers_section(city, limit: int):
    now = timezone.now()
    qs = BusinessOffer.objects.select_related("business", "business__city").filter(
        is_active=True,
        valid_from__lte=now,
        valid_until__gte=now,
        business__publication_status=PublicationStatusChoices.PUBLISHED,
    )
    if city:
        qs = qs.filter(business__city=city)
    return list(qs.order_by("valid_until")[:limit])


def get_suggested_people_section(city, user, limit: int):
    excluded_ids = get_blocked_user_ids(user) | get_muted_user_ids(user)
    qs = (
        PersonalProfile.objects.select_related("user", "selected_city")
        .prefetch_related("interests")
        .filter(
            user__is_active=True,
            user__is_suspended=False,
            profile_visibility=ProfileVisibilityChoices.PUBLIC,
            username__isnull=False,
        )
    )
    if city:
        qs = qs.filter(selected_city=city)
    if user and user.is_authenticated:
        qs = qs.exclude(user=user)
    if excluded_ids:
        qs = qs.exclude(user_id__in=excluded_ids)
    return list(qs.order_by("-created_at")[:limit])


def get_upcoming_events_section(city, limit: int):
    if not apps.is_installed("apps.events"):
        return []
    Event = apps.get_model("events", "Event")
    now = timezone.now()
    qs = Event.objects.select_related("category", "city", "place").filter(
        publication_status=PublicationStatusChoices.PUBLISHED,
        start_datetime__gte=now,
    )
    if city:
        qs = qs.filter(city=city)
    return list(qs.order_by("start_datetime")[:limit])


def get_city_news_section(city, limit: int):
    if not apps.is_installed("apps.community"):
        return []
    Post = apps.get_model("community", "Post")
    qs = Post.objects.select_related("author", "city", "category").filter(
        post_type="city_news",
        moderation_status="published",
    )
    if city:
        qs = qs.filter(city=city)
    return list(qs.order_by("-created_at")[:limit])


def get_community_posts_section(city, user, limit: int):
    if not apps.is_installed("apps.community"):
        return []
    Post = apps.get_model("community", "Post")
    qs = (
        Post.objects.select_related("author", "author__personal_profile", "city", "category")
        .exclude(post_type="city_news")
        .filter(moderation_status="published")
    )
    if city:
        qs = qs.filter(city=city)
    qs = apply_post_visibility_filters(qs, user)
    return list(qs.order_by("-created_at")[:limit])


def get_daily_vibe_poll_section(city):
    if not apps.is_installed("apps.polls"):
        return None
    Poll = apps.get_model("polls", "Poll")
    now = timezone.now()
    qs = Poll.objects.prefetch_related("options").filter(
        is_active=True,
        expires_at__gt=now,
    )
    if city:
        qs = qs.filter(city=city)
    return qs.order_by("-created_at").first()


def get_weekend_plans_section(city, user, limit: int):
    if not apps.is_installed("apps.plans"):
        return []
    excluded_ids = get_blocked_user_ids(user) | get_muted_user_ids(user)
    Plan = apps.get_model("plans", "Plan")
    now = timezone.now()
    horizon = now + timedelta(days=7)
    qs = Plan.objects.select_related("host", "host__personal_profile", "city", "place").filter(
        visibility="public",
        status="open",
        scheduled_at__gte=now,
        scheduled_at__lte=horizon,
    )
    if city:
        qs = qs.filter(city=city)
    if excluded_ids:
        qs = qs.exclude(host_id__in=excluded_ids)
    return list(qs.order_by("scheduled_at")[:limit])

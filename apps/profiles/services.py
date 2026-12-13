from django.apps import apps
from django.db.models import Q
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.cities.services import change_user_city
from apps.profiles.models import PersonalProfile, ProfileVisibilityChoices


def get_or_create_profile(user) -> PersonalProfile:
    profile, _ = PersonalProfile.objects.select_related("selected_city", "user").get_or_create(
        user=user
    )
    return profile


def are_users_blocked(user_a, user_b) -> bool:
    if not user_a or not user_b or not user_a.is_authenticated or not user_b.is_authenticated:
        return False
    if not apps.is_installed("apps.moderation"):
        return False
    UserBlock = apps.get_model("moderation", "UserBlock")
    return UserBlock.objects.filter(
        Q(blocker=user_a, blocked=user_b) | Q(blocker=user_b, blocked=user_a)
    ).exists()


def are_users_connected(user_a, user_b) -> bool:
    if not user_a or not user_b or not user_a.is_authenticated or not user_b.is_authenticated:
        return False
    if not apps.is_installed("apps.social"):
        return False
    ConnectionRequest = apps.get_model("social", "ConnectionRequest")
    return ConnectionRequest.objects.filter(
        Q(sender=user_a, receiver=user_b) | Q(sender=user_b, receiver=user_a),
        status="accepted",
    ).exists()


def get_public_profile_or_error(viewer, username: str) -> PersonalProfile:
    profile = (
        PersonalProfile.objects.select_related("user", "selected_city", "selected_city__state")
        .prefetch_related("interests", "social_links__platform")
        .filter(username__iexact=username, user__is_active=True, user__is_suspended=False)
        .first()
    )
    if not profile:
        raise NotFound("User profile not found.")

    if viewer and viewer.is_authenticated and viewer.id == profile.user_id:
        return profile

    if viewer and viewer.is_authenticated and are_users_blocked(viewer, profile.user):
        raise NotFound("User profile not found.")

    if profile.profile_visibility == ProfileVisibilityChoices.PRIVATE:
        raise PermissionDenied("This profile is private.")

    if profile.profile_visibility == ProfileVisibilityChoices.CONNECTIONS_ONLY:
        if not viewer or not viewer.is_authenticated or not are_users_connected(viewer, profile.user):
            raise PermissionDenied("This profile is visible to connections only.")

    return profile


def update_personal_profile(profile: PersonalProfile, validated_data: dict) -> PersonalProfile:
    interests = validated_data.pop("interests", None)
    favourite_places = validated_data.pop("favourite_places", None)
    selected_city = validated_data.get("selected_city")

    for attr, value in validated_data.items():
        setattr(profile, attr, value)
    profile.save()

    if interests is not None:
        profile.interests.set(interests)

    if favourite_places is not None:
        profile.favourite_places.set(favourite_places)

    if selected_city is not None:
        change_user_city(profile.user, selected_city)

    return profile


def get_user_public_activity(viewer, profile: PersonalProfile) -> dict:
    is_owner = bool(viewer and viewer.is_authenticated and viewer.id == profile.user_id)
    if not is_owner and not profile.show_activity_publicly:
        raise PermissionDenied("This user has chosen not to share activity publicly.")

    activity = {
        "posts": [],
        "plans": [],
        "events_attending": [],
    }

    if apps.is_installed("apps.community"):
        Post = apps.get_model("community", "Post")
        posts = (
            Post.objects.filter(
                author=profile.user,
                moderation_status="published",
            )
            .order_by("-created_at")[:10]
        )
        activity["posts"] = [
            {
                "id": str(p.id),
                "post_type": p.post_type,
                "title": p.title,
                "content": p.content[:240],
                "created_at": p.created_at,
            }
            for p in posts
        ]

    if apps.is_installed("apps.plans"):
        Plan = apps.get_model("plans", "Plan")
        plans = (
            Plan.objects.filter(host=profile.user, visibility="public")
            .exclude(status="cancelled")
            .order_by("-scheduled_at")[:10]
        )
        activity["plans"] = [
            {
                "id": str(pl.id),
                "title": pl.title,
                "scheduled_at": pl.scheduled_at,
                "status": pl.status,
            }
            for pl in plans
        ]

    if apps.is_installed("apps.events"):
        EventRSVP = apps.get_model("events", "EventRSVP")
        rsvps = (
            EventRSVP.objects.select_related("event")
            .filter(user=profile.user, status="going", event__publication_status="published")
            .order_by("-created_at")[:10]
        )
        activity["events_attending"] = [
            {
                "event_id": str(r.event_id),
                "title": r.event.title,
                "start_datetime": r.event.start_datetime,
            }
            for r in rsvps
        ]

    return activity

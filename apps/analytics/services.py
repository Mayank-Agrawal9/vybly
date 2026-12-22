from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.utils import timezone

from apps.businesses.models import Business, BusinessPost
from apps.cities.models import UserSelectedCity
from apps.collaborations.models import (
    ApplicationStatusChoices,
    CollaborationApplication,
    CollaborationInvitation,
)
from apps.common.models import PublicationStatusChoices
from apps.community.models import Post, PostModerationStatusChoices
from apps.creators.models import CreatorProfile
from apps.events.models import Event
from apps.social.models import UserFollow

User = get_user_model()


def get_business_analytics(business: Business) -> dict:
    post_count = business.posts.count()
    offer_count = business.offers.count()
    active_offers = business.offers.filter(is_active=True, valid_until__gte=timezone.now()).count()
    return {
        "business_id": str(business.id),
        "page_views_count": business.page_views.count(),
        "followers_count": business.followers.count(),
        "posts_count": post_count,
        "offers_count": offer_count,
        "active_offers_count": active_offers,
        "enquiries_count": business.enquiries.count(),
        "post_engagement": {
            "tracked": False,
            "note": "Per-business post impression/click tracking is not enabled.",
        },
        "offer_engagement": {
            "tracked": False,
            "note": "Offer redemption/click tracking is not enabled.",
        },
    }


def get_creator_analytics(creator: CreatorProfile) -> dict:
    return {
        "creator_id": str(creator.id),
        "profile_views_count": creator.profile_views.count(),
        "followers_count": UserFollow.objects.filter(following=creator.user).count(),
        "portfolio_items_count": creator.portfolio_items.count(),
        "collaboration_applications_count": CollaborationApplication.objects.filter(
            creator=creator
        ).count(),
        "accepted_collaborations_count": CollaborationApplication.objects.filter(
            creator=creator, status=ApplicationStatusChoices.ACCEPTED
        ).count(),
        "invitations_received_count": CollaborationInvitation.objects.filter(
            creator=creator
        ).count(),
        "portfolio_engagement": {
            "tracked": False,
            "note": "Per-portfolio item impression/click tracking is not enabled.",
        },
    }


def get_platform_analytics() -> dict:
    thirty_days_ago = timezone.now() - timedelta(days=30)
    city_registrations = list(
        UserSelectedCity.objects.filter(is_current=True)
        .values("city__id", "city__name", "city__slug")
        .annotate(users_count=Count("user", distinct=True))
        .order_by("-users_count")
    )
    return {
        "total_users": User.objects.count(),
        "active_users": User.objects.filter(is_active=True, is_suspended=False).count(),
        "recent_active_users_30d": User.objects.filter(
            is_active=True, is_suspended=False, last_login__gte=thirty_days_ago
        ).count(),
        "suspended_users": User.objects.filter(is_suspended=True).count(),
        "city_wise_users": city_registrations,
        "published_businesses": Business.objects.filter(
            publication_status=PublicationStatusChoices.PUBLISHED
        ).count(),
        "published_creators": CreatorProfile.objects.filter(
            publication_status=PublicationStatusChoices.PUBLISHED
        ).count(),
        "published_events": Event.objects.filter(
            publication_status=PublicationStatusChoices.PUBLISHED
        ).count(),
        "published_community_posts": Post.objects.filter(
            moderation_status=PostModerationStatusChoices.PUBLISHED
        ).count(),
    }

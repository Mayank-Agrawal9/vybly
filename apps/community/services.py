from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import AccountModeChoices
from apps.businesses.permissions import get_business_membership
from apps.cities.services import get_user_current_city
from apps.community.models import (
    Post,
    PostComment,
    PostLike,
    PostModerationStatusChoices,
    PostShare,
    PostTypeChoices,
)
from apps.profiles.services import are_users_blocked


@transaction.atomic
def create_post(user, validated_data: dict) -> Post:
    post_type = validated_data.get("post_type", PostTypeChoices.COMMUNITY)
    business = validated_data.get("business")
    city = validated_data.get("city") or get_user_current_city(user)

    if not city:
        raise ValidationError({"city": "City is required for creating a post."})

    if post_type == PostTypeChoices.CITY_NEWS and not user.is_staff:
        raise PermissionDenied("Only editorial administrators can publish city news.")

    if post_type == PostTypeChoices.CREATOR:
        if user.active_mode != AccountModeChoices.CREATOR:
            raise PermissionDenied("Switch to Creator mode to publish a creator post.")

    if post_type == PostTypeChoices.BUSINESS_ANNOUNCEMENT:
        if not business:
            raise ValidationError({"business": "Business is required for business announcements."})
        if user.active_mode != AccountModeChoices.BUSINESS or not get_business_membership(user, business):
            raise PermissionDenied("Authorized Business mode membership is required for business announcements.")
        validated_data["is_promotional"] = True

    if business and validated_data.get("is_promotional"):
        validated_data["is_promotional"] = True

    validated_data["city"] = city
    validated_data["moderation_status"] = PostModerationStatusChoices.PUBLISHED
    return Post.objects.create(author=user, **validated_data)


@transaction.atomic
def like_post(user, post: Post):
    if post.moderation_status != PostModerationStatusChoices.PUBLISHED:
        raise ValidationError({"detail": "Cannot like an unpublished post."})
    if are_users_blocked(user, post.author):
        raise PermissionDenied("Cannot interact with a blocked user's post.")

    like, created = PostLike.objects.get_or_create(post=post, user=user)
    if created:
        Post.objects.filter(id=post.id).update(likes_count=F("likes_count") + 1)
    return like, created


@transaction.atomic
def unlike_post(user, post: Post) -> bool:
    deleted, _ = PostLike.objects.filter(post=post, user=user).delete()
    if deleted:
        Post.objects.filter(id=post.id, likes_count__gt=0).update(likes_count=F("likes_count") - 1)
    return deleted > 0


@transaction.atomic
def add_post_comment(user, post: Post, content: str, parent=None) -> PostComment:
    if post.moderation_status != PostModerationStatusChoices.PUBLISHED:
        raise ValidationError({"detail": "Cannot comment on an unpublished post."})
    if are_users_blocked(user, post.author):
        raise PermissionDenied("Cannot comment on a blocked user's post.")
    if parent and parent.post_id != post.id:
        raise ValidationError({"parent": "Parent comment does not belong to this post."})

    comment = PostComment.objects.create(post=post, author=user, content=content, parent=parent)
    Post.objects.filter(id=post.id).update(comments_count=F("comments_count") + 1)
    return comment


@transaction.atomic
def share_post(user, post: Post, caption: str = "") -> PostShare:
    if post.moderation_status != PostModerationStatusChoices.PUBLISHED:
        raise ValidationError({"detail": "Cannot share an unpublished post."})
    if are_users_blocked(user, post.author):
        raise PermissionDenied("Cannot share a blocked user's post.")

    share = PostShare.objects.create(post=post, user=user, caption=caption)
    Post.objects.filter(id=post.id).update(shares_count=F("shares_count") + 1)
    return share

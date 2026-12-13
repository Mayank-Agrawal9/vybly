from django.apps import apps
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import activate_mode
from apps.businesses.models import (
    Business,
    BusinessEnquiry,
    BusinessFollow,
    BusinessMember,
    BusinessMemberRoleChoices,
    BusinessPageSettings,
    BusinessPageView,
)
from apps.common.models import PublicationStatusChoices


def _generate_unique_slug(name: str) -> str:
    base_slug = slugify(name) or "business"
    slug = base_slug
    counter = 1
    while Business.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


@transaction.atomic
def create_business_page(owner, validated_data: dict) -> Business:
    if not validated_data.get("slug"):
        validated_data["slug"] = _generate_unique_slug(validated_data["name"])

    business = Business.objects.create(owner=owner, **validated_data)
    BusinessMember.objects.create(
        business=business,
        user=owner,
        role=BusinessMemberRoleChoices.OWNER,
        is_active=True,
    )
    BusinessPageSettings.objects.create(business=business)

    # Activate Business mode and switch to it so owner can manage the page seamlessly
    activate_mode(owner, AccountModeChoices.BUSINESS, switch=True)
    return business


@transaction.atomic
def publish_business_page(business: Business) -> Business:
    if not business.name or not business.city_id or not business.category_id:
        raise ValidationError({"detail": "Business name, category, and city are required before publishing."})
    business.publication_status = PublicationStatusChoices.PUBLISHED
    if not business.published_at:
        business.published_at = timezone.now()
    business.save(update_fields=["publication_status", "published_at", "updated_at"])
    return business


def follow_business(user, business: Business):
    if business.publication_status != PublicationStatusChoices.PUBLISHED:
        raise ValidationError({"detail": "Cannot follow an unpublished business."})
    obj, created = BusinessFollow.objects.get_or_create(business=business, user=user)
    return obj, created


def unfollow_business(user, business: Business):
    deleted, _ = BusinessFollow.objects.filter(business=business, user=user).delete()
    return deleted > 0


def record_business_page_view(business: Business, viewer=None):
    if business.publication_status != PublicationStatusChoices.PUBLISHED:
        return
    BusinessPageView.objects.create(
        business=business,
        viewer=viewer if (viewer and viewer.is_authenticated) else None,
    )


def get_business_dashboard_metrics(business: Business) -> dict:
    now = timezone.now()
    return {
        "business_id": str(business.id),
        "publication_status": business.publication_status,
        "page_views_count": business.page_views.count(),
        "followers_count": business.followers.count(),
        "posts_count": business.posts.count(),
        "active_offers_count": business.offers.filter(is_active=True, valid_until__gte=now).count(),
        "total_enquiries_count": business.enquiries.count(),
        "new_enquiries_count": business.enquiries.filter(status="new").count(),
    }


@transaction.atomic
def create_business_enquiry(sender, business: Business, validated_data: dict) -> BusinessEnquiry:
    settings_obj = getattr(business, "page_settings", None)
    if settings_obj and not settings_obj.allow_enquiries:
        raise ValidationError({"detail": "This business is not accepting enquiries at this time."})

    enquiry = BusinessEnquiry.objects.create(
        business=business,
        sender=sender,
        **validated_data,
    )

    if apps.is_installed("apps.notifications"):
        from apps.notifications.services import notify_business_members

        notify_business_members(
            business=business,
            category="business_enquiry",
            title=f"New enquiry for {business.name}",
            body=enquiry.subject,
            reference_type="business_enquiry",
            reference_id=enquiry.id,
        )
    return enquiry

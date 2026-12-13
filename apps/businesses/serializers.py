from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.businesses.models import (
    Business,
    BusinessCategory,
    BusinessEnquiry,
    BusinessImage,
    BusinessMember,
    BusinessMemberRoleChoices,
    BusinessOffer,
    BusinessOpeningHour,
    BusinessPageSettings,
    BusinessPost,
    BusinessSocialLink,
)
from apps.cities.models import City
from apps.common.models import PublicationStatusChoices

User = get_user_model()


class BusinessCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessCategory
        fields = ["id", "name", "slug", "description", "icon", "display_order"]


class BusinessImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessImage
        fields = ["id", "image", "caption", "display_order"]


class BusinessOpeningHourSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessOpeningHour
        fields = ["id", "day_of_week", "open_time", "close_time", "is_closed"]


class BusinessSocialLinkSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source="platform.name", read_only=True)
    platform_slug = serializers.CharField(source="platform.slug", read_only=True)

    class Meta:
        model = BusinessSocialLink
        fields = ["id", "platform", "platform_name", "platform_slug", "url", "display_order"]
        read_only_fields = ["id", "platform_name", "platform_slug"]


class BusinessPageSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessPageSettings
        fields = ["allow_enquiries", "show_contact_number", "show_email", "auto_reply_message"]


class BusinessListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    followers_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Business
        fields = [
            "id",
            "name",
            "slug",
            "logo",
            "cover_image",
            "description",
            "category",
            "category_name",
            "city",
            "city_name",
            "city_slug",
            "area",
            "publication_status",
            "followers_count",
            "published_at",
            "created_at",
        ]


class BusinessDetailSerializer(BusinessListSerializer):
    gallery = BusinessImageSerializer(many=True, read_only=True)
    opening_hours = BusinessOpeningHourSerializer(many=True, read_only=True)
    social_links = BusinessSocialLinkSerializer(many=True, read_only=True)
    contact_number = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    is_following = serializers.SerializerMethodField()

    class Meta(BusinessListSerializer.Meta):
        fields = BusinessListSerializer.Meta.fields + [
            "full_address",
            "contact_number",
            "email",
            "website",
            "gallery",
            "opening_hours",
            "social_links",
            "is_following",
            "updated_at",
        ]

    def get_contact_number(self, obj):
        settings_obj = getattr(obj, "page_settings", None)
        if settings_obj and not settings_obj.show_contact_number:
            return ""
        return obj.contact_number

    def get_email(self, obj):
        settings_obj = getattr(obj, "page_settings", None)
        if settings_obj and not settings_obj.show_email:
            return ""
        return obj.email

    def get_is_following(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.followers.filter(user=request.user).exists()


class BusinessWriteSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)
    category = serializers.PrimaryKeyRelatedField(queryset=BusinessCategory.objects.filter(is_active=True))
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True))

    class Meta:
        model = Business
        fields = [
            "id",
            "name",
            "slug",
            "logo",
            "cover_image",
            "description",
            "category",
            "city",
            "area",
            "full_address",
            "contact_number",
            "email",
            "website",
        ]
        read_only_fields = ["id"]


class BusinessMemberSerializer(serializers.ModelSerializer):
    mobile_number = serializers.CharField(source="user.mobile_number", read_only=True)

    class Meta:
        model = BusinessMember
        fields = ["id", "user", "mobile_number", "role", "is_active", "created_at"]
        read_only_fields = ["id", "mobile_number", "created_at"]


class BusinessMemberCreateSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    role = serializers.ChoiceField(
        choices=[
            (BusinessMemberRoleChoices.ADMIN, "Admin"),
            (BusinessMemberRoleChoices.EDITOR, "Editor"),
        ],
        default=BusinessMemberRoleChoices.EDITOR,
    )

    def validate_user_id(self, value):
        if not User.objects.filter(id=value, is_active=True, is_suspended=False).exists():
            raise serializers.ValidationError("Active user not found.")
        return value


class BusinessPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessPost
        fields = [
            "id",
            "business",
            "author",
            "title",
            "content",
            "image",
            "is_promotional",
            "publication_status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "business", "author", "is_promotional", "created_at", "updated_at"]

    def validate_publication_status(self, value):
        if value not in (PublicationStatusChoices.DRAFT, PublicationStatusChoices.PUBLISHED):
            raise serializers.ValidationError("Business posts can only be draft or published.")
        return value


class BusinessOfferSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(default=True, required=False)

    class Meta:
        model = BusinessOffer
        fields = [
            "id",
            "business",
            "title",
            "description",
            "offer_code",
            "discount_text",
            "terms",
            "valid_from",
            "valid_until",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "business", "created_at"]

    def validate(self, attrs):
        valid_from = attrs.get("valid_from")
        valid_until = attrs.get("valid_until")
        if valid_from and valid_until and valid_until <= valid_from:
            raise serializers.ValidationError({"valid_until": "valid_until must be after valid_from."})
        return attrs


class BusinessEnquirySerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)

    class Meta:
        model = BusinessEnquiry
        fields = [
            "id",
            "business",
            "sender_id",
            "subject",
            "message",
            "status",
            "reply_note",
            "replied_at",
            "created_at",
        ]
        read_only_fields = ["id", "business", "sender_id", "status", "reply_note", "replied_at", "created_at"]

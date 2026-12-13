from rest_framework import serializers

from apps.businesses.models import Business
from apps.cities.models import City
from apps.community.models import Post, PostCategory, PostComment, PostImage, PostShare


class PostCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PostCategory
        fields = ["id", "name", "slug", "description", "icon"]


class PostImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostImage
        fields = ["id", "image", "caption", "display_order"]


class PostCommentSerializer(serializers.ModelSerializer):
    author_id = serializers.UUIDField(source="author.id", read_only=True)
    author_username = serializers.SerializerMethodField()

    class Meta:
        model = PostComment
        fields = ["id", "post", "author_id", "author_username", "parent", "content", "created_at"]
        read_only_fields = ["id", "post", "author_id", "author_username", "created_at"]

    def get_author_username(self, obj):
        p = getattr(obj.author, "personal_profile", None)
        return p.username if p else None


class PostListSerializer(serializers.ModelSerializer):
    author_id = serializers.UUIDField(source="author.id", read_only=True)
    author_username = serializers.SerializerMethodField()
    city_name = serializers.CharField(source="city.name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    business_name = serializers.CharField(source="business.name", read_only=True, default=None)
    images = PostImageSerializer(many=True, read_only=True)
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            "id",
            "author_id",
            "author_username",
            "city",
            "city_name",
            "city_slug",
            "category",
            "category_name",
            "business",
            "business_name",
            "post_type",
            "title",
            "content",
            "is_promotional",
            "moderation_status",
            "likes_count",
            "comments_count",
            "shares_count",
            "images",
            "is_liked",
            "created_at",
            "updated_at",
        ]

    def get_author_username(self, obj):
        p = getattr(obj.author, "personal_profile", None)
        return p.username if p else None

    def get_is_liked(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.likes.filter(user=request.user).exists()


class PostWriteSerializer(serializers.ModelSerializer):
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True), required=False)
    category = serializers.PrimaryKeyRelatedField(
        queryset=PostCategory.objects.filter(is_active=True), required=False, allow_null=True
    )
    business = serializers.PrimaryKeyRelatedField(
        queryset=Business.objects.all(), required=False, allow_null=True
    )
    is_promotional = serializers.BooleanField(default=False, required=False)

    class Meta:
        model = Post
        fields = ["city", "category", "business", "post_type", "title", "content", "is_promotional"]


class PostShareSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostShare
        fields = ["id", "post", "caption", "created_at"]
        read_only_fields = ["id", "post", "created_at"]

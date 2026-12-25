from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.community.models import Post, PostCategory, PostComment, PostModerationStatusChoices
from apps.community.serializers import (
    PostCategorySerializer,
    PostCommentSerializer,
    PostListSerializer,
    PostShareSerializer,
    PostWriteSerializer,
)
from apps.community.services import (
    add_post_comment,
    create_post,
    like_post,
    share_post,
    unlike_post,
)
from apps.discovery.selectors import (
    apply_post_visibility_filters,
    get_blocked_user_ids,
    get_muted_user_ids,
)


class PostCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PostCategorySerializer
    queryset = PostCategory.objects.filter(is_active=True)


class PostViewSet(viewsets.ModelViewSet):
    filterset_fields = ["city__slug", "post_type", "category__slug", "is_promotional"]
    search_fields = ["title", "content"]
    ordering_fields = ["created_at", "likes_count", "comments_count"]

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        qs = (
            Post.objects.select_related(
                "author", "author__personal_profile", "city", "category", "business"
            )
            .prefetch_related("images")
            .filter(
                moderation_status=PostModerationStatusChoices.PUBLISHED,
                author__is_active=True,
                author__is_suspended=False,
            )
        )
        return apply_post_visibility_filters(qs, self.request.user)

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return PostWriteSerializer
        return PostListSerializer

    def create(self, request, *args, **kwargs):
        serializer = PostWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = create_post(request.user, serializer.validated_data)
        return success_response(
            data=PostListSerializer(post, context={"request": request}).data,
            message="Post created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(
            data=PostListSerializer(instance, context={"request": request}).data,
            message="Post retrieved successfully.",
        )

    def perform_update(self, serializer):
        post = self.get_object()
        if post.author_id != self.request.user.id and not self.request.user.is_staff:
            raise PermissionDenied("You can only edit your own posts.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.author_id != self.request.user.id and not self.request.user.is_staff:
            raise PermissionDenied("You can only delete your own posts.")
        instance.moderation_status = PostModerationStatusChoices.REMOVED
        instance.save(update_fields=["moderation_status", "updated_at"])


class PostLikeAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Like a community post")
    def post(self, request, id):
        post = get_object_or_404(Post, id=id)
        _, created = like_post(request.user, post)
        post.refresh_from_db(fields=["likes_count"])
        return success_response(
            data={"liked": True, "likes_count": post.likes_count},
            message="Post liked." if created else "Post already liked.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(summary="Unlike a community post")
    def delete(self, request, id):
        post = get_object_or_404(Post, id=id)
        unlike_post(request.user, post)
        post.refresh_from_db(fields=["likes_count"])
        return success_response(
            data={"liked": False, "likes_count": post.likes_count},
            message="Post unliked.",
        )


class PostCommentListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = PostCommentSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        post = get_object_or_404(
            Post,
            id=self.kwargs["id"],
            moderation_status=PostModerationStatusChoices.PUBLISHED,
        )
        excluded = get_blocked_user_ids(self.request.user) | get_muted_user_ids(self.request.user)
        qs = PostComment.objects.select_related("author__personal_profile").filter(
            post=post,
            is_removed=False,
        )
        if excluded:
            qs = qs.exclude(author_id__in=excluded)
        return qs

    def create(self, request, *args, **kwargs):
        post = get_object_or_404(Post, id=self.kwargs["id"])
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = add_post_comment(
            request.user,
            post,
            content=serializer.validated_data["content"],
            parent=serializer.validated_data.get("parent"),
        )
        return success_response(
            data=self.get_serializer(comment).data,
            message="Comment added successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class PostShareAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=PostShareSerializer, summary="Share a community post")
    def post(self, request, id):
        post = get_object_or_404(Post, id=id)
        serializer = PostShareSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        share = share_post(request.user, post, caption=serializer.validated_data.get("caption", ""))
        return success_response(
            data=PostShareSerializer(share).data,
            message="Post shared successfully.",
            status_code=status.HTTP_201_CREATED,
        )

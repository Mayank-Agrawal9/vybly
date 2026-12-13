from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.community.views import (
    PostCategoryListAPIView,
    PostCommentListCreateAPIView,
    PostLikeAPIView,
    PostShareAPIView,
    PostViewSet,
)

router = DefaultRouter()
router.register("posts", PostViewSet, basename="posts")

urlpatterns = [
    path("posts/categories/", PostCategoryListAPIView.as_view(), name="post-categories"),
    path("posts/<uuid:id>/like/", PostLikeAPIView.as_view(), name="post-like"),
    path("posts/<uuid:id>/comments/", PostCommentListCreateAPIView.as_view(), name="post-comments"),
    path("posts/<uuid:id>/share/", PostShareAPIView.as_view(), name="post-share"),
    path("", include(router.urls)),
]

from django.urls import path

from apps.social.views import (
    AcceptConnectionAPIView,
    CancelConnectionAPIView,
    ConnectionRequestsListAPIView,
    ConnectionsListAPIView,
    DeclineConnectionAPIView,
    FollowersListAPIView,
    FollowingListAPIView,
    FollowUserAPIView,
    SendConnectionRequestAPIView,
    UnfollowUserAPIView,
)

urlpatterns = [
    path("social/follow/<uuid:user_id>/", FollowUserAPIView.as_view(), name="social-follow"),
    path("social/unfollow/<uuid:user_id>/", UnfollowUserAPIView.as_view(), name="social-unfollow"),
    path("social/connect/<uuid:user_id>/", SendConnectionRequestAPIView.as_view(), name="social-connect"),
    path("social/connections/<uuid:id>/accept/", AcceptConnectionAPIView.as_view(), name="social-connection-accept"),
    path("social/connections/<uuid:id>/decline/", DeclineConnectionAPIView.as_view(), name="social-connection-decline"),
    path("social/connections/<uuid:id>/cancel/", CancelConnectionAPIView.as_view(), name="social-connection-cancel"),
    path("social/followers/", FollowersListAPIView.as_view(), name="social-followers"),
    path("social/following/", FollowingListAPIView.as_view(), name="social-following"),
    path("social/connections/", ConnectionsListAPIView.as_view(), name="social-connections"),
    path("social/connection-requests/", ConnectionRequestsListAPIView.as_view(), name="social-connection-requests"),
]

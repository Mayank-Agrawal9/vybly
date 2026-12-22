from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.discovery.selectors import get_blocked_user_ids
from apps.social.models import ConnectionRequest, ConnectionStatusChoices, UserFollow
from apps.social.serializers import (
    ConnectionRequestSerializer,
    SocialUserSummarySerializer,
    UserFollowSerializer,
)
from apps.social.services import (
    accept_connection_request,
    cancel_connection_request,
    decline_connection_request,
    follow_user,
    send_connection_request,
    unfollow_user,
)

User = get_user_model()


class FollowUserAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Follow a user")
    def post(self, request, user_id):
        target = get_object_or_404(User, id=user_id)
        follow_obj, created = follow_user(request.user, target)
        return success_response(
            data=UserFollowSerializer(follow_obj).data,
            message="User followed successfully." if created else "Already following this user.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class UnfollowUserAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Unfollow a user")
    def delete(self, request, user_id):
        target = get_object_or_404(User, id=user_id)
        unfollow_user(request.user, target)
        return success_response(
            data={"unfollowed_user_id": str(target.id)},
            message="User unfollowed successfully.",
        )


class SendConnectionRequestAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Send a mutual connection request")
    def post(self, request, user_id):
        target = get_object_or_404(User, id=user_id)
        conn = send_connection_request(request.user, target)
        return success_response(
            data=ConnectionRequestSerializer(conn).data,
            message="Connection request sent successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class AcceptConnectionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Accept a connection request")
    def post(self, request, id):
        conn = get_object_or_404(ConnectionRequest, id=id)
        updated = accept_connection_request(request.user, conn)
        return success_response(
            data=ConnectionRequestSerializer(updated).data,
            message="Connection request accepted.",
        )


class DeclineConnectionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Decline a connection request")
    def post(self, request, id):
        conn = get_object_or_404(ConnectionRequest, id=id)
        updated = decline_connection_request(request.user, conn)
        return success_response(
            data=ConnectionRequestSerializer(updated).data,
            message="Connection request declined.",
        )


class CancelConnectionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Cancel an outgoing connection request")
    def post(self, request, id):
        conn = get_object_or_404(ConnectionRequest, id=id)
        updated = cancel_connection_request(request.user, conn)
        return success_response(
            data=ConnectionRequestSerializer(updated).data,
            message="Connection request cancelled.",
        )


class FollowersListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = UserFollowSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserFollow.objects.none()
        blocked = get_blocked_user_ids(self.request.user)
        qs = UserFollow.objects.select_related(
            "follower__personal_profile", "following__personal_profile"
        ).filter(following=self.request.user)
        if blocked:
            qs = qs.exclude(follower_id__in=blocked)
        return qs


class FollowingListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = UserFollowSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserFollow.objects.none()
        blocked = get_blocked_user_ids(self.request.user)
        qs = UserFollow.objects.select_related(
            "follower__personal_profile", "following__personal_profile"
        ).filter(follower=self.request.user)
        if blocked:
            qs = qs.exclude(following_id__in=blocked)
        return qs


class ConnectionsListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = SocialUserSummarySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        blocked = get_blocked_user_ids(self.request.user)
        accepted = ConnectionRequest.objects.filter(
            Q(sender=self.request.user) | Q(receiver=self.request.user),
            status=ConnectionStatusChoices.ACCEPTED,
        )
        other_ids = [
            c.receiver_id if c.sender_id == self.request.user.id else c.sender_id
            for c in accepted
        ]
        qs = User.objects.select_related("personal_profile").filter(
            id__in=other_ids, is_active=True, is_suspended=False
        )
        if blocked:
            qs = qs.exclude(id__in=blocked)
        return qs


class ConnectionRequestsListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = ConnectionRequestSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ConnectionRequest.objects.none()
        direction = self.request.query_params.get("direction", "incoming")
        qs = ConnectionRequest.objects.select_related(
            "sender__personal_profile", "receiver__personal_profile"
        ).filter(status=ConnectionStatusChoices.PENDING)
        if direction == "outgoing":
            return qs.filter(sender=self.request.user)
        return qs.filter(receiver=self.request.user)

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.discovery.services import resolve_city_context
from apps.polls.models import Poll
from apps.polls.serializers import CastVoteSerializer, PollSerializer
from apps.polls.services import cast_poll_vote


class DailyVibePollAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Get active Daily Vibe poll for the selected city")
    def get(self, request):
        city = resolve_city_context(request.user, request.query_params.get("city"))
        now = timezone.now()
        qs = Poll.objects.select_related("city").prefetch_related("options").filter(
            is_active=True,
            starts_at__lte=now,
            expires_at__gt=now,
        )
        if city:
            qs = qs.filter(city=city)
        poll = qs.order_by("-starts_at").first()
        if not poll:
            return success_response(data=None, message="No active daily poll found.")
        return success_response(
            data=PollSerializer(poll, context={"request": request}).data,
            message="Daily poll retrieved successfully.",
        )


class PollDetailAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Retrieve poll details")
    def get(self, request, id):
        poll = get_object_or_404(Poll.objects.select_related("city").prefetch_related("options"), id=id)
        return success_response(
            data=PollSerializer(poll, context={"request": request}).data,
            message="Poll retrieved successfully.",
        )


class PollVoteAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=CastVoteSerializer, summary="Vote in a poll (one vote per user)")
    def post(self, request, id):
        serializer = CastVoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cast_poll_vote(request.user, poll_id=id, option_id=serializer.validated_data["option_id"])
        poll = get_object_or_404(Poll.objects.select_related("city").prefetch_related("options"), id=id)
        return success_response(
            data=PollSerializer(poll, context={"request": request}).data,
            message="Vote recorded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class PollResultsAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Retrieve poll results")
    def get(self, request, id):
        poll = get_object_or_404(Poll.objects.select_related("city").prefetch_related("options"), id=id)
        return success_response(
            data=PollSerializer(poll, context={"request": request}).data,
            message="Poll results retrieved successfully.",
        )

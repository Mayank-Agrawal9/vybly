from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.discovery.selectors import get_blocked_user_ids
from apps.plans.models import Plan, PlanVisibilityChoices
from apps.plans.serializers import (
    PlanDetailSerializer,
    PlanJoinActionSerializer,
    PlanJoinRequestSerializer,
    PlanListSerializer,
    PlanRequestDecisionSerializer,
    PlanWriteSerializer,
)
from apps.plans.services import (
    accept_plan_join_request,
    cancel_plan,
    create_plan,
    decline_plan_join_request,
    leave_plan,
    request_to_join_plan,
)


class PlanListCreateAPIView(generics.ListCreateAPIView):
    filterset_fields = ["city__slug", "visibility", "status", "area"]
    search_fields = ["title", "description", "area"]
    ordering_fields = ["scheduled_at", "created_at"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        blocked = get_blocked_user_ids(self.request.user)
        qs = (
            Plan.objects.select_related("host", "host__personal_profile", "city", "place")
            .prefetch_related("participants__user__personal_profile")
            .filter(host__is_active=True, host__is_suspended=False)
        )
        if blocked:
            qs = qs.exclude(host_id__in=blocked)

        user = self.request.user
        if user.is_authenticated:
            return qs.filter(
                Q(visibility=PlanVisibilityChoices.PUBLIC)
                | Q(host=user)
                | Q(participants__user=user, participants__is_active=True)
            ).distinct()
        return qs.filter(visibility=PlanVisibilityChoices.PUBLIC)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return PlanWriteSerializer
        return PlanListSerializer

    def create(self, request, *args, **kwargs):
        serializer = PlanWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = create_plan(request.user, serializer.validated_data)
        return success_response(
            data=PlanDetailSerializer(plan).data,
            message="Plan created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class PlanDetailUpdateAPIView(generics.RetrieveUpdateAPIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        return Plan.objects.select_related("host", "host__personal_profile", "city", "place").prefetch_related(
            "participants__user__personal_profile"
        )

    def get_serializer_class(self):
        if self.request.method in ["PUT", "PATCH"]:
            return PlanWriteSerializer
        return PlanDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        plan = self.get_object()
        if request.user.is_authenticated and plan.host_id in get_blocked_user_ids(request.user):
            raise PermissionDenied("You cannot view this plan.")
        if plan.visibility == PlanVisibilityChoices.PRIVATE:
            is_member = request.user.is_authenticated and (
                plan.host_id == request.user.id
                or plan.participants.filter(user=request.user, is_active=True).exists()
            )
            if not is_member:
                raise PermissionDenied("This plan is private.")
        return success_response(
            data=PlanDetailSerializer(plan).data,
            message="Plan retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        plan = self.get_object()
        if plan.host_id != request.user.id:
            raise PermissionDenied("Only the plan host can update this plan.")
        partial = kwargs.pop("partial", False)
        serializer = PlanWriteSerializer(plan, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return success_response(
            data=PlanDetailSerializer(updated).data,
            message="Plan updated successfully.",
        )


class PlanJoinAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=PlanJoinActionSerializer, summary="Request to join a plan")
    def post(self, request, id):
        serializer = PlanJoinActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = request_to_join_plan(
            request.user,
            plan_id=id,
            message=serializer.validated_data.get("message", ""),
        )
        return success_response(
            data=PlanJoinRequestSerializer(req).data,
            message="Join request submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class PlanAcceptRequestAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=PlanRequestDecisionSerializer, summary="Accept a plan join request (host only)")
    def post(self, request, id):
        serializer = PlanRequestDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = accept_plan_join_request(
            request.user,
            plan_id=id,
            request_id=serializer.validated_data.get("request_id"),
            requester_id=serializer.validated_data.get("user_id"),
        )
        return success_response(
            data=PlanJoinRequestSerializer(req).data,
            message="Join request accepted.",
        )


class PlanDeclineRequestAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=PlanRequestDecisionSerializer, summary="Decline a plan join request (host only)")
    def post(self, request, id):
        serializer = PlanRequestDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = decline_plan_join_request(
            request.user,
            plan_id=id,
            request_id=serializer.validated_data.get("request_id"),
            requester_id=serializer.validated_data.get("user_id"),
        )
        return success_response(
            data=PlanJoinRequestSerializer(req).data,
            message="Join request declined.",
        )


class PlanLeaveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Leave a plan")
    def post(self, request, id):
        plan = leave_plan(request.user, plan_id=id)
        return success_response(
            data={"plan_id": str(plan.id), "status": plan.status},
            message="You have left the plan.",
        )


class PlanCancelAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Cancel a plan (host only)")
    def post(self, request, id):
        plan = cancel_plan(request.user, plan_id=id)
        return success_response(
            data={"plan_id": str(plan.id), "status": plan.status},
            message="Plan cancelled successfully.",
        )

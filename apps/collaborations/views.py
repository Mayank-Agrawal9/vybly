from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AccountModeChoices
from apps.businesses.permissions import get_business_membership
from apps.collaborations.models import (
    ApplicationStatusChoices,
    CollaborationApplication,
    CollaborationCategory,
    CollaborationInvitation,
    CollaborationOpportunity,
    OpportunityStatusChoices,
)
from apps.collaborations.serializers import (
    CollaborationApplicationCreateSerializer,
    CollaborationApplicationSerializer,
    CollaborationCategorySerializer,
    CollaborationDecisionSerializer,
    CollaborationInvitationSerializer,
    CollaborationOpportunitySerializer,
    CollaborationOpportunityWriteSerializer,
)
from apps.collaborations.services import (
    apply_to_opportunity,
    create_collaboration_invitation,
    create_opportunity,
    respond_to_invitation,
    transition_application_status,
)
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response


class CollaborationCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CollaborationCategorySerializer
    queryset = CollaborationCategory.objects.filter(is_active=True)


class OpportunityListCreateAPIView(generics.ListCreateAPIView):
    filterset_fields = ["city__slug", "compensation_type", "is_onsite_required", "status", "business"]
    search_fields = ["title", "description", "deliverables"]
    ordering_fields = ["application_deadline", "created_at"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        qs = CollaborationOpportunity.objects.select_related(
            "business", "city", "collaboration_category"
        ).prefetch_related("creator_categories")

        user = self.request.user
        if user.is_authenticated:
            return qs.filter(
                Q(status=OpportunityStatusChoices.OPEN)
                | Q(business__members__user=user, business__members__is_active=True)
            ).distinct()
        return qs.filter(status=OpportunityStatusChoices.OPEN)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CollaborationOpportunityWriteSerializer
        return CollaborationOpportunitySerializer

    def create(self, request, *args, **kwargs):
        serializer = CollaborationOpportunityWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        opp = create_opportunity(request.user, serializer.validated_data)
        return success_response(
            data=CollaborationOpportunitySerializer(opp).data,
            message="Collaboration opportunity created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class OpportunityDetailUpdateAPIView(generics.RetrieveUpdateAPIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        return CollaborationOpportunity.objects.select_related(
            "business", "city", "collaboration_category"
        ).prefetch_related("creator_categories")

    def get_serializer_class(self):
        if self.request.method in ["PUT", "PATCH"]:
            return CollaborationOpportunityWriteSerializer
        return CollaborationOpportunitySerializer

    def retrieve(self, request, *args, **kwargs):
        opp = self.get_object()
        if opp.status != OpportunityStatusChoices.OPEN:
            if not request.user.is_authenticated or not get_business_membership(request.user, opp.business):
                raise PermissionDenied("You do not have permission to view this opportunity.")
        return success_response(
            data=CollaborationOpportunitySerializer(opp).data,
            message="Opportunity retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        opp = self.get_object()
        if request.user.active_mode != AccountModeChoices.BUSINESS or not get_business_membership(
            request.user, opp.business
        ):
            raise PermissionDenied("Authorized Business mode membership required.")
        partial = kwargs.pop("partial", True)
        serializer = CollaborationOpportunityWriteSerializer(opp, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return success_response(
            data=CollaborationOpportunitySerializer(updated).data,
            message="Opportunity updated successfully.",
        )


class ApplyToOpportunityAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=CollaborationApplicationCreateSerializer, summary="Apply to a collaboration opportunity as a creator")
    def post(self, request, id):
        opp = get_object_or_404(CollaborationOpportunity, id=id)
        serializer = CollaborationApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = apply_to_opportunity(request.user, opp, serializer.validated_data)
        return success_response(
            data=CollaborationApplicationSerializer(application).data,
            message="Application submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class ApplicationListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = CollaborationApplicationSerializer
    filterset_fields = ["status", "opportunity"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CollaborationApplication.objects.none()
        user = self.request.user
        qs = CollaborationApplication.objects.select_related(
            "opportunity", "opportunity__business", "creator"
        )
        if user.active_mode == AccountModeChoices.BUSINESS:
            return qs.filter(
                opportunity__business__members__user=user,
                opportunity__business__members__is_active=True,
            ).distinct()
        return qs.filter(creator__user=user)


class ApplicationDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Retrieve collaboration application detail")
    def get(self, request, id):
        app_obj = get_object_or_404(
            CollaborationApplication.objects.select_related(
                "opportunity", "opportunity__business", "creator"
            ),
            id=id,
        )
        is_applicant = app_obj.creator.user_id == request.user.id
        is_biz_member = bool(get_business_membership(request.user, app_obj.opportunity.business))
        if not is_applicant and not is_biz_member:
            raise PermissionDenied("You do not have access to this application.")

        if is_biz_member and request.user.active_mode == AccountModeChoices.BUSINESS:
            if app_obj.status == ApplicationStatusChoices.SUBMITTED:
                transition_application_status(request.user, app_obj, ApplicationStatusChoices.VIEWED)

        return success_response(
            data=CollaborationApplicationSerializer(app_obj).data,
            message="Application retrieved successfully.",
        )


class _BaseApplicationActionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    target_status = None

    def post(self, request, id):
        app_obj = get_object_or_404(
            CollaborationApplication.objects.select_related("opportunity", "opportunity__business", "creator"),
            id=id,
        )
        serializer = CollaborationDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = transition_application_status(
            request.user,
            app_obj,
            target_status=self.target_status,
            decision_note=serializer.validated_data.get("decision_note", ""),
        )
        return success_response(
            data=CollaborationApplicationSerializer(updated).data,
            message=f"Application marked as {self.target_status}.",
        )


class ApplicationShortlistAPIView(_BaseApplicationActionAPIView):
    target_status = ApplicationStatusChoices.SHORTLISTED


class ApplicationAcceptAPIView(_BaseApplicationActionAPIView):
    target_status = ApplicationStatusChoices.ACCEPTED


class ApplicationDeclineAPIView(_BaseApplicationActionAPIView):
    target_status = ApplicationStatusChoices.DECLINED


class ApplicationWithdrawAPIView(_BaseApplicationActionAPIView):
    target_status = ApplicationStatusChoices.WITHDRAWN


class InvitationListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = CollaborationInvitationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CollaborationApplication.objects.none()
        user = self.request.user
        qs = CollaborationInvitation.objects.select_related("business", "creator", "opportunity")
        if user.active_mode == AccountModeChoices.BUSINESS:
            return qs.filter(
                business__members__user=user,
                business__members__is_active=True,
            ).distinct()
        return qs.filter(creator__user=user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = create_collaboration_invitation(request.user, serializer.validated_data)
        return success_response(
            data=self.get_serializer(invitation).data,
            message="Collaboration invitation sent successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class InvitationAcceptAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    def post(self, request, id):
        inv = get_object_or_404(CollaborationInvitation, id=id)
        updated = respond_to_invitation(request.user, inv, accept=True)
        return success_response(
            data=CollaborationInvitationSerializer(updated).data,
            message="Invitation accepted.",
        )


class InvitationDeclineAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    def post(self, request, id):
        inv = get_object_or_404(CollaborationInvitation, id=id)
        updated = respond_to_invitation(request.user, inv, accept=False)
        return success_response(
            data=CollaborationInvitationSerializer(updated).data,
            message="Invitation declined.",
        )

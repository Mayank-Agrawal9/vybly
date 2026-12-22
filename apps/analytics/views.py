from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AccountModeChoices
from apps.accounts.permissions import RequireAccountMode
from apps.analytics.services import (
    get_business_analytics,
    get_creator_analytics,
    get_platform_analytics,
)
from apps.businesses.models import Business
from apps.businesses.permissions import IsBusinessMemberAndMode
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.creators.models import CreatorProfile


class BusinessAnalyticsAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessMemberAndMode]

    @extend_schema(summary="Get real database-backed business analytics")
    def get(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        return success_response(
            data=get_business_analytics(business),
            message="Business analytics retrieved successfully.",
        )


class CreatorAnalyticsAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, RequireAccountMode(AccountModeChoices.CREATOR)]

    @extend_schema(summary="Get real database-backed creator analytics")
    def get(self, request):
        creator = CreatorProfile.objects.filter(user=request.user).first()
        if not creator:
            raise NotFound("Creator profile not found.")
        return success_response(
            data=get_creator_analytics(creator),
            message="Creator analytics retrieved successfully.",
        )


class PlatformAnalyticsAPIView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(summary="Get platform-wide admin analytics")
    def get(self, request):
        return success_response(
            data=get_platform_analytics(),
            message="Platform analytics retrieved successfully.",
        )

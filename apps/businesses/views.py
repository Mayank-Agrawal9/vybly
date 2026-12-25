from django.apps import apps
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AccountModeChoices
from apps.businesses.filters import BusinessFilter
from apps.businesses.models import (
    Business,
    BusinessCategory,
    BusinessEnquiry,
    BusinessMember,
    BusinessMemberRoleChoices,
    BusinessOffer,
    BusinessOpeningHour,
    BusinessPageSettings,
    BusinessPost,
)
from apps.businesses.permissions import (
    IsBusinessAdminOrOwnerAndMode,
    IsBusinessMemberAndMode,
    get_business_membership,
)
from apps.businesses.selectors import get_business_by_identifier, get_visible_businesses_queryset
from apps.businesses.serializers import (
    BusinessCategorySerializer,
    BusinessDetailSerializer,
    BusinessEnquirySerializer,
    BusinessListSerializer,
    BusinessMemberCreateSerializer,
    BusinessMemberSerializer,
    BusinessOfferSerializer,
    BusinessOpeningHourSerializer,
    BusinessPageSettingsSerializer,
    BusinessPostSerializer,
    BusinessWriteSerializer,
)
from apps.businesses.services import (
    create_business_enquiry,
    create_business_page,
    follow_business,
    get_business_dashboard_metrics,
    publish_business_page,
    record_business_page_view,
    unfollow_business,
)
from apps.common.models import PublicationStatusChoices
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response

User = get_user_model()


class BusinessCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = BusinessCategorySerializer
    queryset = BusinessCategory.objects.filter(is_active=True)


class BusinessListCreateAPIView(generics.ListCreateAPIView):
    filterset_class = BusinessFilter
    search_fields = ["name", "description", "area", "category__name"]
    ordering_fields = ["name", "created_at", "published_at", "followers_count"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        mine = self.request.query_params.get("mine", "").lower() == "true"
        return get_visible_businesses_queryset(self.request.user, mine=mine)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return BusinessWriteSerializer
        return BusinessListSerializer

    def create(self, request, *args, **kwargs):
        serializer = BusinessWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        business = create_business_page(request.user, serializer.validated_data)
        return success_response(
            data=BusinessDetailSerializer(business, context={"request": request}).data,
            message="Business page created in draft mode. Complete details and publish when ready.",
            status_code=status.HTTP_201_CREATED,
        )


class BusinessDetailUpdateAPIView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended(), IsBusinessMemberAndMode()]

    def _get_business_or_404(self, identifier):
        qs = get_visible_businesses_queryset(self.request.user)
        business = get_business_by_identifier(identifier, queryset=qs)
        if not business:
            from rest_framework.exceptions import NotFound

            raise NotFound("Business not found.")
        return business

    @extend_schema(summary="Retrieve business page by slug or ID")
    def get(self, request, identifier):
        business = self._get_business_or_404(identifier)
        record_business_page_view(business, viewer=request.user)
        return success_response(
            data=BusinessDetailSerializer(business, context={"request": request}).data,
            message="Business retrieved successfully.",
        )

    @extend_schema(request=BusinessWriteSerializer, summary="Full update of business page")
    def put(self, request, identifier):
        return self._update(request, identifier, partial=False)

    @extend_schema(request=BusinessWriteSerializer, summary="Partial update of business page")
    def patch(self, request, identifier):
        return self._update(request, identifier, partial=True)

    def _update(self, request, identifier, partial):
        business = self._get_business_or_404(identifier)
        self.check_object_permissions(request, business)
        serializer = BusinessWriteSerializer(business, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return success_response(
            data=BusinessDetailSerializer(updated, context={"request": request}).data,
            message="Business updated successfully.",
        )


class BusinessPublishAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessAdminOrOwnerAndMode]

    @extend_schema(summary="Publish a business page")
    def post(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        publish_business_page(business)
        return success_response(
            data=BusinessDetailSerializer(business, context={"request": request}).data,
            message="Business page published successfully.",
        )


class BusinessFollowAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Follow a published business")
    def post(self, request, id):
        business = get_object_or_404(Business, id=id)
        _, created = follow_business(request.user, business)
        return success_response(
            data={"following": True, "business_id": str(business.id)},
            message="Business followed successfully." if created else "Already following this business.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(summary="Unfollow a business")
    def delete(self, request, id):
        business = get_object_or_404(Business, id=id)
        unfollow_business(request.user, business)
        return success_response(
            data={"following": False, "business_id": str(business.id)},
            message="Business unfollowed successfully.",
        )


class BusinessSaveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Save a business to saved items")
    def post(self, request, id):
        business = get_object_or_404(
            Business,
            id=id,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        if apps.is_installed("apps.saved_items"):
            from apps.saved_items.services import save_entity

            saved, created = save_entity(request.user, "business", business)
            return success_response(
                data={"saved": True, "saved_item_id": str(saved.id), "business_id": str(business.id)},
                message="Business saved successfully." if created else "Business is already saved.",
                status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )
        return success_response(data={"saved": True, "business_id": str(business.id)}, message="Business saved.")

    @extend_schema(summary="Unsave a business")
    def delete(self, request, id):
        business = get_object_or_404(Business, id=id)
        if apps.is_installed("apps.saved_items"):
            from apps.saved_items.services import unsave_entity

            unsave_entity(request.user, "business", business)
        return success_response(data={"saved": False, "business_id": str(business.id)}, message="Business removed from saved items.")


class BusinessDashboardAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessMemberAndMode]

    @extend_schema(summary="Get real database-backed business dashboard analytics")
    def get(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        return success_response(
            data=get_business_dashboard_metrics(business),
            message="Business dashboard retrieved successfully.",
        )


class BusinessPostListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = BusinessPostSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended(), IsBusinessMemberAndMode()]

    def get_business(self):
        return get_object_or_404(Business, id=self.kwargs["id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return BusinessPost.objects.none()
        business = self.get_business()
        qs = BusinessPost.objects.filter(business=business)
        membership = get_business_membership(self.request.user, business)
        if membership:
            return qs
        return qs.filter(publication_status=PublicationStatusChoices.PUBLISHED)

    def create(self, request, *args, **kwargs):
        business = self.get_business()
        self.check_object_permissions(request, business)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save(business=business, author=request.user, is_promotional=True)
        return success_response(
            data=self.get_serializer(post).data,
            message="Business post created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class BusinessOfferListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = BusinessOfferSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended(), IsBusinessMemberAndMode()]

    def get_business(self):
        return get_object_or_404(Business, id=self.kwargs["id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return BusinessOffer.objects.none()
        business = self.get_business()
        qs = BusinessOffer.objects.filter(business=business)
        membership = get_business_membership(self.request.user, business)
        if membership:
            return qs
        return qs.filter(is_active=True, valid_until__gte=timezone.now())

    def create(self, request, *args, **kwargs):
        business = self.get_business()
        self.check_object_permissions(request, business)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        offer = serializer.save(business=business)
        return success_response(
            data=self.get_serializer(offer).data,
            message="Business offer created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class BusinessEnquiryListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = BusinessEnquirySerializer
    permission_classes = [IsAuthenticated, IsNotSuspended]

    def get_business(self):
        return get_object_or_404(Business, id=self.kwargs["id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return BusinessEnquiry.objects.none()
        business = self.get_business()
        membership = get_business_membership(self.request.user, business)
        if membership and self.request.user.active_mode == AccountModeChoices.BUSINESS:
            return BusinessEnquiry.objects.select_related("sender").filter(business=business)
        return BusinessEnquiry.objects.filter(business=business, sender=self.request.user)

    def create(self, request, *args, **kwargs):
        business = self.get_business()
        if business.publication_status != PublicationStatusChoices.PUBLISHED:
            raise ValidationError({"detail": "Cannot send enquiries to an unpublished business."})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enquiry = create_business_enquiry(request.user, business, serializer.validated_data)
        return success_response(
            data=self.get_serializer(enquiry).data,
            message="Business enquiry submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class BusinessEventCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessMemberAndMode]

    @extend_schema(summary="Create an organized event on behalf of a business")
    def post(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        if not apps.is_installed("apps.events"):
            raise ValidationError({"detail": "Events module is not yet enabled."})

        from apps.events.serializers import EventWriteSerializer, EventDetailSerializer
        from apps.events.services import create_business_event

        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = create_business_event(request.user, business, serializer.validated_data)
        return success_response(
            data=EventDetailSerializer(event, context={"request": request}).data,
            message="Business event created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class BusinessMemberListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessAdminOrOwnerAndMode]

    @extend_schema(summary="List business team members")
    def get(self, request, id):
        business = get_object_or_404(Business, id=id)
        if not get_business_membership(request.user, business):
            raise PermissionDenied("You are not a member of this business.")
        members = BusinessMember.objects.select_related("user").filter(business=business, is_active=True)
        return success_response(
            data=BusinessMemberSerializer(members, many=True).data,
            message="Business members retrieved successfully.",
        )

    @extend_schema(request=BusinessMemberCreateSerializer, summary="Add a business team member")
    def post(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        serializer = BusinessMemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_user = get_object_or_404(User, id=serializer.validated_data["user_id"])
        member, created = BusinessMember.objects.update_or_create(
            business=business,
            user=target_user,
            defaults={"role": serializer.validated_data["role"], "is_active": True},
        )
        return success_response(
            data=BusinessMemberSerializer(member).data,
            message="Business member added successfully." if created else "Business member role updated.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class BusinessSettingsUpdateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessAdminOrOwnerAndMode]

    @extend_schema(request=BusinessPageSettingsSerializer, summary="Update business page settings")
    def patch(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        settings_obj, _ = BusinessPageSettings.objects.get_or_create(business=business)
        serializer = BusinessPageSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=serializer.data,
            message="Business settings updated successfully.",
        )


class BusinessOpeningHoursUpdateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, IsBusinessMemberAndMode]

    @extend_schema(request=BusinessOpeningHourSerializer(many=True), summary="Set business opening hours")
    def put(self, request, id):
        business = get_object_or_404(Business, id=id)
        self.check_object_permissions(request, business)
        serializer = BusinessOpeningHourSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        BusinessOpeningHour.objects.filter(business=business).delete()
        created = [
            BusinessOpeningHour.objects.create(business=business, **item)
            for item in serializer.validated_data
        ]
        return success_response(
            data=BusinessOpeningHourSerializer(created, many=True).data,
            message="Opening hours updated successfully.",
        )

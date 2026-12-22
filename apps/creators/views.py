from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AccountModeChoices
from apps.accounts.permissions import RequireAccountMode
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.creators.filters import CreatorFilter
from apps.creators.models import CreatorCategory, CreatorPortfolio, CreatorProfile
from apps.creators.selectors import get_public_creators_queryset
from apps.creators.serializers import (
    CreatorCategorySerializer,
    CreatorDetailSerializer,
    CreatorListSerializer,
    CreatorPortfolioSerializer,
    CreatorProfileWriteSerializer,
)
from apps.creators.services import (
    activate_creator_profile,
    record_creator_profile_view,
    update_creator_profile,
)
from apps.profiles.services import are_users_blocked


class CreatorCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CreatorCategorySerializer
    queryset = CreatorCategory.objects.filter(is_active=True)


class CreatorActivateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(request=CreatorProfileWriteSerializer, summary="Create creator profile and activate Creator mode")
    def post(self, request):
        serializer = CreatorProfileWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = activate_creator_profile(request.user, serializer.validated_data)
        return success_response(
            data=CreatorDetailSerializer(profile).data,
            message="Creator profile created and Creator mode activated.",
            status_code=status.HTTP_201_CREATED,
        )


class CreatorListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CreatorListSerializer
    filterset_class = CreatorFilter
    search_fields = ["display_name", "bio", "collaboration_interests", "user__personal_profile__username"]
    ordering_fields = ["is_featured", "created_at", "display_name"]

    def get_queryset(self):
        return get_public_creators_queryset()


class CreatorProfileUpdateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended, RequireAccountMode(AccountModeChoices.CREATOR)]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def _get_creator(self, user):
        profile = CreatorProfile.objects.filter(user=user).first()
        if not profile:
            raise NotFound("Creator profile not found. Activate creator mode first.")
        return profile

    @extend_schema(request=CreatorProfileWriteSerializer, summary="Full update of creator profile")
    def put(self, request):
        return self._update(request, partial=False)

    @extend_schema(request=CreatorProfileWriteSerializer, summary="Partial update of creator profile")
    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, partial):
        profile = self._get_creator(request.user)
        serializer = CreatorProfileWriteSerializer(profile, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = update_creator_profile(profile, serializer.validated_data)
        return success_response(
            data=CreatorDetailSerializer(updated).data,
            message="Creator profile updated successfully.",
        )


class CreatorPortfolioViewSet(viewsets.ModelViewSet):
    serializer_class = CreatorPortfolioSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = CreatorPortfolio.objects.none()

    def get_permissions(self):
        return [IsAuthenticated(), IsNotSuspended(), RequireAccountMode(AccountModeChoices.CREATOR)]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CreatorPortfolio.objects.none()
        return CreatorPortfolio.objects.filter(creator__user=self.request.user)

    def perform_create(self, serializer):
        creator = get_object_or_404(CreatorProfile, user=self.request.user)
        serializer.save(creator=creator)


class CreatorDetailByUsernameAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Retrieve creator profile by username")
    def get(self, request, username):
        creator = (
            get_public_creators_queryset()
            .filter(user__personal_profile__username__iexact=username)
            .first()
        )
        if not creator:
            raise NotFound("Creator profile not found.")
        if request.user.is_authenticated and are_users_blocked(request.user, creator.user):
            raise NotFound("Creator profile not found.")

        record_creator_profile_view(creator, viewer=request.user)
        return success_response(
            data=CreatorDetailSerializer(creator).data,
            message="Creator profile retrieved successfully.",
        )

from drf_spectacular.utils import extend_schema
from rest_framework import generics, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.profiles.models import InterestTag, UserSocialLink
from apps.profiles.serializers import (
    InterestTagSerializer,
    PersonalProfileMeSerializer,
    PublicPersonalProfileSerializer,
    UserPrivacySettingsSerializer,
    UserSocialLinkSerializer,
)
from apps.profiles.services import (
    get_or_create_profile,
    get_public_profile_or_error,
    get_user_public_activity,
    update_personal_profile,
)


class MyProfileAPIView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = PersonalProfileMeSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    http_method_names = ["get", "put", "patch", "head", "options"]

    def get_object(self):
        return get_or_create_profile(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        profile = self.get_object()
        return success_response(
            data=self.get_serializer(profile).data,
            message="Profile retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        profile = self.get_object()
        serializer = self.get_serializer(profile, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = update_personal_profile(profile, serializer.validated_data)
        return success_response(
            data=self.get_serializer(updated).data,
            message="Profile updated successfully.",
        )


class UserSettingsAPIView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = UserPrivacySettingsSerializer
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        return get_or_create_profile(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        return success_response(
            data=self.get_serializer(self.get_object()).data,
            message="User settings retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=serializer.data,
            message="User settings updated successfully.",
        )


class PublicProfileDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicPersonalProfileSerializer

    @extend_schema(summary="Get public profile by username (respecting privacy controls)")
    def get(self, request, username):
        profile = get_public_profile_or_error(request.user, username)
        return success_response(
            data=self.get_serializer(profile).data,
            message="User profile retrieved successfully.",
        )


class PublicProfileActivityAPIView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicPersonalProfileSerializer

    @extend_schema(summary="Get user public activity (respecting privacy settings)")
    def get(self, request, username):
        profile = get_public_profile_or_error(request.user, username)
        activity = get_user_public_activity(request.user, profile)
        return success_response(
            data=activity,
            message="User activity retrieved successfully.",
        )


class InterestTagListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = InterestTagSerializer
    queryset = InterestTag.objects.filter(is_active=True)


class UserSocialLinkViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = UserSocialLinkSerializer
    queryset = UserSocialLink.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserSocialLink.objects.none()
        profile = get_or_create_profile(self.request.user)
        return UserSocialLink.objects.select_related("platform").filter(profile=profile)

    def perform_create(self, serializer):
        profile = get_or_create_profile(self.request.user)
        serializer.save(profile=profile)

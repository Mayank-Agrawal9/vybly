from django.apps import apps
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.businesses.models import Business
from apps.businesses.serializers import BusinessListSerializer
from apps.common.models import PublicationStatusChoices
from apps.common.responses import success_response
from apps.creators.models import CreatorProfile
from apps.creators.serializers import CreatorListSerializer
from apps.discovery.selectors import get_blocked_user_ids
from apps.discovery.services import build_home_dashboard, resolve_city_context
from apps.places.models import Place
from apps.places.serializers import PlaceListSerializer
from apps.profiles.models import PersonalProfile, ProfileVisibilityChoices
from apps.profiles.serializers import PublicPersonalProfileSerializer


class HomeDashboardAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Retrieve city-aware home dashboard sections")
    def get(self, request):
        city_slug = request.query_params.get("city")
        try:
            limit = min(max(int(request.query_params.get("limit", 5)), 1), 20)
        except ValueError:
            limit = 5
        payload = build_home_dashboard(request, city_slug=city_slug, limit=limit)
        return success_response(data=payload, message="Home dashboard retrieved successfully.")


class ExploreOverviewAPIView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Explore overview across people, places, businesses, creators, and events")
    def get(self, request):
        city = resolve_city_context(request.user, request.query_params.get("city"))
        dashboard = build_home_dashboard(request, city_slug=city.slug if city else None, limit=5)
        return success_response(
            data={
                "city": dashboard["selected_city"],
                "places": dashboard["trending_places"],
                "businesses": dashboard["popular_businesses"],
                "creators": dashboard["local_creators"],
                "events": dashboard["upcoming_events"],
                "people": dashboard["suggested_people"],
            },
            message="Explore overview retrieved successfully.",
        )


class ExplorePeopleAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicPersonalProfileSerializer

    def get_queryset(self):
        user = self.request.user
        blocked_ids = get_blocked_user_ids(user)
        qs = (
            PersonalProfile.objects.select_related("user", "selected_city")
            .prefetch_related("interests", "social_links__platform")
            .filter(
                user__is_active=True,
                user__is_suspended=False,
                username__isnull=False,
                profile_visibility=ProfileVisibilityChoices.PUBLIC,
            )
        )
        if user.is_authenticated:
            qs = qs.exclude(user=user)
        if blocked_ids:
            qs = qs.exclude(user_id__in=blocked_ids)

        city = self.request.query_params.get("city")
        area = self.request.query_params.get("area")
        interest = self.request.query_params.get("interest")
        q = self.request.query_params.get("q")
        connection_context = self.request.query_params.get("connection")

        if city:
            qs = qs.filter(selected_city__slug__iexact=city)
        if area:
            qs = qs.filter(area__icontains=area)
        if interest:
            qs = qs.filter(interests__slug__iexact=interest)
        if q:
            qs = qs.filter(
                Q(full_name__icontains=q) | Q(username__icontains=q) | Q(bio__icontains=q)
            )

        if connection_context == "following" and user.is_authenticated and apps.is_installed("apps.social"):
            UserFollow = apps.get_model("social", "UserFollow")
            following_ids = UserFollow.objects.filter(follower=user).values_list("following_id", flat=True)
            qs = qs.filter(user_id__in=following_ids)

        sort = self.request.query_params.get("sort", "recent")
        if sort == "name":
            return qs.distinct().order_by("full_name", "username")
        return qs.distinct().order_by("-created_at")


class ExplorePlacesAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlaceListSerializer

    def get_queryset(self):
        qs = Place.objects.select_related("category", "city").filter(
            publication_status=PublicationStatusChoices.PUBLISHED,
            city__is_active=True,
        )
        city = self.request.query_params.get("city")
        category = self.request.query_params.get("category")
        area = self.request.query_params.get("area")
        q = self.request.query_params.get("q")
        sort = self.request.query_params.get("sort", "trending")

        if city:
            qs = qs.filter(city__slug__iexact=city)
        if category:
            qs = qs.filter(category__slug__iexact=category)
        if area:
            qs = qs.filter(area__icontains=area)
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(description__icontains=q) | Q(area__icontains=q)
            )

        if sort == "recent":
            return qs.order_by("-created_at")
        return qs.order_by("-is_trending", "-is_featured", "name")


class ExploreBusinessesAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = BusinessListSerializer

    def get_queryset(self):
        qs = (
            Business.objects.select_related("category", "city")
            .annotate(followers_count=Count("followers", distinct=True))
            .filter(
                publication_status=PublicationStatusChoices.PUBLISHED,
                city__is_active=True,
            )
        )
        city = self.request.query_params.get("city")
        category = self.request.query_params.get("category")
        area = self.request.query_params.get("area")
        q = self.request.query_params.get("q")
        sort = self.request.query_params.get("sort", "popular")

        if city:
            qs = qs.filter(city__slug__iexact=city)
        if category:
            qs = qs.filter(category__slug__iexact=category)
        if area:
            qs = qs.filter(area__icontains=area)
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(description__icontains=q) | Q(area__icontains=q)
            )

        if sort == "recent":
            return qs.order_by("-published_at", "-created_at")
        return qs.order_by("-followers_count", "-published_at")


class ExploreCreatorsAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CreatorListSerializer

    def get_queryset(self):
        blocked_ids = get_blocked_user_ids(self.request.user)
        qs = (
            CreatorProfile.objects.select_related(
                "user", "user__personal_profile", "city", "availability"
            )
            .prefetch_related("categories")
            .filter(
                publication_status=PublicationStatusChoices.PUBLISHED,
                user__is_active=True,
                user__is_suspended=False,
                city__is_active=True,
            )
        )
        if blocked_ids:
            qs = qs.exclude(user_id__in=blocked_ids)

        city = self.request.query_params.get("city")
        category = self.request.query_params.get("category")
        available = self.request.query_params.get("available")
        q = self.request.query_params.get("q")
        sort = self.request.query_params.get("sort", "trending")

        if city:
            qs = qs.filter(city__slug__iexact=city)
        if category:
            qs = qs.filter(categories__slug__iexact=category)
        if available is not None:
            qs = qs.filter(
                availability__is_available_for_collaborations=(available.lower() == "true")
            )
        if q:
            qs = qs.filter(
                Q(display_name__icontains=q)
                | Q(bio__icontains=q)
                | Q(collaboration_interests__icontains=q)
            )

        if sort == "recent":
            return qs.distinct().order_by("-created_at")
        return qs.distinct().order_by("-is_featured", "-created_at")


class ExploreEventsAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        from apps.events.serializers import EventListSerializer

        return EventListSerializer

    def get_queryset(self):
        if not apps.is_installed("apps.events"):
            return Place.objects.none()
        Event = apps.get_model("events", "Event")
        qs = Event.objects.select_related("category", "city", "place").filter(
            publication_status=PublicationStatusChoices.PUBLISHED,
            city__is_active=True,
        )
        city = self.request.query_params.get("city")
        category = self.request.query_params.get("category")
        area = self.request.query_params.get("area")
        date_str = self.request.query_params.get("date")
        is_free = self.request.query_params.get("is_free")
        q = self.request.query_params.get("q")
        sort = self.request.query_params.get("sort", "upcoming")

        if city:
            qs = qs.filter(city__slug__iexact=city)
        if category:
            qs = qs.filter(category__slug__iexact=category)
        if area:
            qs = qs.filter(Q(venue__icontains=area) | Q(place__area__icontains=area))
        if date_str:
            qs = qs.filter(start_datetime__date=date_str)
        if is_free is not None:
            if is_free.lower() == "true":
                qs = qs.filter(Q(price__isnull=True) | Q(price=0))
            else:
                qs = qs.filter(price__gt=0)
        if q:
            qs = qs.filter(
                Q(title__icontains=q) | Q(description__icontains=q) | Q(venue__icontains=q)
            )

        if sort == "recent":
            return qs.order_by("-created_at")
        return qs.filter(start_datetime__gte=timezone.now()).order_by("start_datetime")

    def list(self, request, *args, **kwargs):
        if not apps.is_installed("apps.events"):
            return success_response(data=[], message="Events module is not yet active.")
        return super().list(request, *args, **kwargs)

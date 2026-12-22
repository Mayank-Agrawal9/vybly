from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.models import PublicationStatusChoices
from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.discovery.selectors import get_blocked_user_ids
from apps.events.models import Event, EventCategory, EventRSVP, RSVPStatusChoices
from apps.events.serializers import (
    EventAttendeeSerializer,
    EventCategorySerializer,
    EventDetailSerializer,
    EventListSerializer,
    EventRSVPActionSerializer,
    EventWriteSerializer,
)
from apps.events.services import can_manage_event, cancel_event_rsvp, create_event, rsvp_to_event


class EventCategoryListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventCategorySerializer
    queryset = EventCategory.objects.filter(is_active=True)


class EventListCreateAPIView(generics.ListCreateAPIView):
    filterset_fields = ["city__slug", "category__slug", "publication_status"]
    search_fields = ["title", "description", "venue"]
    ordering_fields = ["start_datetime", "created_at", "price"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        qs = Event.objects.select_related("category", "city", "place", "business").prefetch_related(
            "rsvps"
        )
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return qs
        if user.is_authenticated:
            return qs.filter(
                Q(publication_status=PublicationStatusChoices.PUBLISHED) | Q(created_by=user)
            ).distinct()
        return qs.filter(publication_status=PublicationStatusChoices.PUBLISHED)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return EventWriteSerializer
        return EventListSerializer

    def create(self, request, *args, **kwargs):
        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = create_event(request.user, serializer.validated_data)
        return success_response(
            data=EventDetailSerializer(event, context={"request": request}).data,
            message="Event created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class EventDetailUpdateAPIView(generics.RetrieveUpdateAPIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsNotSuspended()]

    def get_queryset(self):
        return Event.objects.select_related("category", "city", "place", "business").prefetch_related(
            "gallery", "organizers", "rsvps"
        )

    def get_serializer_class(self):
        if self.request.method in ["PUT", "PATCH"]:
            return EventWriteSerializer
        return EventDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        event = self.get_object()
        if event.publication_status != PublicationStatusChoices.PUBLISHED and not can_manage_event(
            request.user, event
        ):
            raise PermissionDenied("You do not have permission to view this event.")
        return success_response(
            data=EventDetailSerializer(event, context={"request": request}).data,
            message="Event retrieved successfully.",
        )

    def update(self, request, *args, **kwargs):
        event = self.get_object()
        if not can_manage_event(request.user, event):
            raise PermissionDenied("Only the event organizer or staff can update this event.")
        partial = kwargs.pop("partial", False)
        serializer = EventWriteSerializer(event, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return success_response(
            data=EventDetailSerializer(updated, context={"request": request}).data,
            message="Event updated successfully.",
        )


class EventRSVPAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=EventRSVPActionSerializer, summary="RSVP to an event (going or interested)")
    def post(self, request, id):
        serializer = EventRSVPActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rsvp = rsvp_to_event(
            request.user,
            event_id=id,
            target_status=serializer.validated_data["status"],
        )
        return success_response(
            data={"event_id": str(rsvp.event_id), "status": rsvp.status},
            message=f"RSVP updated to {rsvp.status}.",
        )

    @extend_schema(summary="Cancel RSVP for an event")
    def delete(self, request, id):
        event = get_object_or_404(Event, id=id)
        rsvp = cancel_event_rsvp(request.user, event)
        return success_response(
            data={"event_id": str(rsvp.event_id), "status": rsvp.status},
            message="RSVP cancelled.",
        )


class EventAttendeesListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventAttendeeSerializer

    def get_queryset(self):
        event = get_object_or_404(
            Event,
            id=self.kwargs["id"],
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        blocked = get_blocked_user_ids(self.request.user)
        qs = EventRSVP.objects.select_related("user__personal_profile").filter(
            event=event,
            status=RSVPStatusChoices.GOING,
            user__is_active=True,
            user__is_suspended=False,
        )
        if blocked:
            qs = qs.exclude(user_id__in=blocked)
        return qs.order_by("created_at")

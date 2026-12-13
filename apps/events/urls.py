from django.urls import path

from apps.events.views import (
    EventAttendeesListAPIView,
    EventCategoryListAPIView,
    EventDetailUpdateAPIView,
    EventListCreateAPIView,
    EventRSVPAPIView,
)

urlpatterns = [
    path("events/categories/", EventCategoryListAPIView.as_view(), name="event-categories"),
    path("events/", EventListCreateAPIView.as_view(), name="event-list-create"),
    path("events/<uuid:id>/", EventDetailUpdateAPIView.as_view(), name="event-detail-update"),
    path("events/<uuid:id>/rsvp/", EventRSVPAPIView.as_view(), name="event-rsvp"),
    path("events/<uuid:id>/attendees/", EventAttendeesListAPIView.as_view(), name="event-attendees"),
]

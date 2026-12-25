from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.events.models import EventCategory

User = get_user_model()


class EventsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.cat = EventCategory.objects.create(name="Music", slug="music")
        self.organizer = User.objects.create_user(mobile_number="+919876530001")
        self.u1 = User.objects.create_user(mobile_number="+919876530002")
        self.u2 = User.objects.create_user(mobile_number="+919876530003")

    def test_event_creation_rsvp_capacity_and_attendees(self):
        self.client.force_authenticate(user=self.organizer)
        now = timezone.now()
        resp = self.client.post(
            "/api/v1/events/",
            {
                "title": "Indie Acoustic Night",
                "description": "Live acoustic music in Vijay Nagar",
                "category": str(self.cat.id),
                "city": str(self.city.id),
                "venue": "The Courtyard",
                "start_datetime": (now + timedelta(days=2)).isoformat(),
                "end_datetime": (now + timedelta(days=2, hours=3)).isoformat(),
                "capacity": 1,
                "publication_status": "published",
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        event_id = resp.data["data"]["id"]

        # u1 RSVPs going (fills capacity=1)
        self.client.force_authenticate(user=self.u1)
        r1 = self.client.post(f"/api/v1/events/{event_id}/rsvp/", {"status": "going"})
        self.assertEqual(r1.status_code, status.HTTP_200_OK)

        # Updating same user's RSVP to interested frees capacity cleanly
        # First u2 tries going while capacity full -> fails
        self.client.force_authenticate(user=self.u2)
        r2_fail = self.client.post(f"/api/v1/events/{event_id}/rsvp/", {"status": "going"})
        self.assertEqual(r2_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # u1 cancels RSVP
        self.client.force_authenticate(user=self.u1)
        r1_cancel = self.client.delete(f"/api/v1/events/{event_id}/rsvp/")
        self.assertEqual(r1_cancel.status_code, status.HTTP_200_OK)

        # Now u2 can RSVP going
        self.client.force_authenticate(user=self.u2)
        r2_ok = self.client.post(f"/api/v1/events/{event_id}/rsvp/", {"status": "going"})
        self.assertEqual(r2_ok.status_code, status.HTTP_200_OK)

        attendees = self.client.get(f"/api/v1/events/{event_id}/attendees/")
        self.assertEqual(attendees.status_code, status.HTTP_200_OK)
        self.assertEqual(len(attendees.data["data"]), 1)

    def test_upcoming_event_reminders_are_idempotent(self):
        from apps.events.models import Event, EventRSVP, RSVPStatusChoices
        from apps.events.tasks import send_upcoming_event_reminders_task
        from apps.common.models import PublicationStatusChoices

        now = timezone.now()
        ev = Event.objects.create(
            title="Morning Heritage Walk",
            slug="morning-heritage-walk",
            description="Walk",
            category=self.cat,
            city=self.city,
            venue="Rajwada",
            created_by=self.organizer,
            start_datetime=now + timedelta(hours=6),
            end_datetime=now + timedelta(hours=8),
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        EventRSVP.objects.create(event=ev, user=self.u1, status=RSVPStatusChoices.GOING)

        first = send_upcoming_event_reminders_task()
        second = send_upcoming_event_reminders_task()
        self.assertEqual(first["reminders_sent"], 1)
        self.assertEqual(second["reminders_sent"], 0)

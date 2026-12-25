from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State

User = get_user_model()


class PlansTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.host = User.objects.create_user(mobile_number="+919876530010")
        self.u1 = User.objects.create_user(mobile_number="+919876530011")
        self.u2 = User.objects.create_user(mobile_number="+919876530012")

    def test_plan_join_accept_limit_leave_and_cancel(self):
        self.client.force_authenticate(user=self.host)
        resp = self.client.post(
            "/api/v1/plans/",
            {
                "title": "Saturday 9 PM - Sarafa food walk",
                "description": "Looking for one more foodie",
                "city": str(self.city.id),
                "area": "Sarafa Bazaar",
                "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "participant_limit": 2,
                "visibility": "public",
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        plan_id = resp.data["data"]["id"]

        # u1 requests to join
        self.client.force_authenticate(user=self.u1)
        j1 = self.client.post(f"/api/v1/plans/{plan_id}/join/", {"message": "Count me in!"})
        self.assertEqual(j1.status_code, status.HTTP_201_CREATED)
        req_id = j1.data["data"]["id"]

        # Non-host cannot accept
        bad_acc = self.client.post(f"/api/v1/plans/{plan_id}/accept-request/", {"request_id": req_id})
        self.assertEqual(bad_acc.status_code, status.HTTP_403_FORBIDDEN)

        # Host accepts u1 -> plan reaches participant_limit=2 and becomes full
        self.client.force_authenticate(user=self.host)
        ok_acc = self.client.post(f"/api/v1/plans/{plan_id}/accept-request/", {"request_id": req_id})
        self.assertEqual(ok_acc.status_code, status.HTTP_200_OK)

        # u2 cannot join full plan
        self.client.force_authenticate(user=self.u2)
        j2 = self.client.post(f"/api/v1/plans/{plan_id}/join/")
        self.assertEqual(j2.status_code, status.HTTP_400_BAD_REQUEST)

        # u1 leaves -> plan opens again
        self.client.force_authenticate(user=self.u1)
        leave = self.client.post(f"/api/v1/plans/{plan_id}/leave/")
        self.assertEqual(leave.status_code, status.HTTP_200_OK)
        self.assertEqual(leave.data["data"]["status"], "open")

        # Host cancels
        self.client.force_authenticate(user=self.host)
        cancel = self.client.post(f"/api/v1/plans/{plan_id}/cancel/")
        self.assertEqual(cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel.data["data"]["status"], "cancelled")

    def test_upcoming_plan_reminders_are_idempotent(self):
        from apps.plans.models import Plan, PlanParticipant, PlanParticipantRoleChoices
        from apps.plans.tasks import send_upcoming_plan_reminders_task

        plan = Plan.objects.create(
            host=self.host,
            title="Chhappan Chai",
            city=self.city,
            area="Palasia",
            scheduled_at=timezone.now() + timedelta(hours=4),
            participant_limit=4,
        )
        PlanParticipant.objects.create(plan=plan, user=self.host, role=PlanParticipantRoleChoices.HOST)

        first = send_upcoming_plan_reminders_task()
        second = send_upcoming_plan_reminders_task()
        self.assertEqual(first["reminders_sent"], 1)
        self.assertEqual(second["reminders_sent"], 0)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.polls.models import Poll, PollOption

User = get_user_model()


class DailyVibePollsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(
            name="Indore", slug="indore", state=self.state, country=self.country, is_featured=True
        )
        now = timezone.now()
        self.poll = Poll.objects.create(
            city=self.city,
            question="Best Sunday breakfast in Indore?",
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(hours=12),
            is_active=True,
        )
        self.opt1 = PollOption.objects.create(poll=self.poll, text="Poha Jalebi", display_order=1)
        self.opt2 = PollOption.objects.create(poll=self.poll, text="Kachori", display_order=2)
        self.user = User.objects.create_user(mobile_number="+919876510030")

    def test_daily_poll_and_single_vote_constraint(self):
        daily = self.client.get("/api/v1/polls/daily/?city=indore")
        self.assertEqual(daily.status_code, status.HTTP_200_OK)
        self.assertEqual(daily.data["data"]["id"], str(self.poll.id))

        self.client.force_authenticate(user=self.user)
        vote1 = self.client.post(
            f"/api/v1/polls/{self.poll.id}/vote/",
            {"option_id": str(self.opt1.id)},
        )
        self.assertEqual(vote1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(vote1.data["data"]["total_votes"], 1)

        # Second vote rejected
        vote2 = self.client.post(
            f"/api/v1/polls/{self.poll.id}/vote/",
            {"option_id": str(self.opt2.id)},
        )
        self.assertEqual(vote2.status_code, status.HTTP_400_BAD_REQUEST)

        results = self.client.get(f"/api/v1/polls/{self.poll.id}/results/")
        self.assertEqual(results.status_code, status.HTTP_200_OK)
        self.assertEqual(results.data["data"]["total_votes"], 1)

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.cities.models import City, Country, State
from apps.creators.models import CreatorCategory
from apps.profiles.models import PersonalProfile

User = get_user_model()


class CreatorManagementTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN", phone_code="+91")
        self.state = State.objects.create(country=self.country, name="Madhya Pradesh", code="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.cat = CreatorCategory.objects.create(name="Food", slug="food")
        self.user = User.objects.create_user(mobile_number="+919876500020", is_mobile_verified=True)
        PersonalProfile.objects.create(user=self.user, username="indore_creator", selected_city=self.city)

    def test_creator_activation_portfolio_and_mode_guard(self):
        self.client.force_authenticate(user=self.user)
        act_resp = self.client.post(
            "/api/v1/creators/activate/",
            {
                "display_name": "Rohan Eats Indore",
                "bio": "Street food explorer",
                "city": str(self.city.id),
                "categories": [str(self.cat.id)],
                "availability": {"is_available_for_collaborations": True},
            },
            format="json",
        )
        self.assertEqual(act_resp.status_code, status.HTTP_201_CREATED)
        self.user.refresh_from_db()
        self.assertEqual(self.user.active_mode, AccountModeChoices.CREATOR)

        port_resp = self.client.post(
            "/api/v1/creators/portfolio/",
            {"title": "Sarafa Midnight Reel", "media_type": "video_link", "external_url": "https://example.com/reel"},
        )
        self.assertEqual(port_resp.status_code, status.HTTP_201_CREATED)

        # Switch to personal mode -> portfolio creation blocked
        self.client.post("/api/v1/modes/switch/", {"mode": "personal"})
        blocked_resp = self.client.post(
            "/api/v1/creators/portfolio/",
            {"title": "Another", "media_type": "article"},
        )
        self.assertEqual(blocked_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Public retrieval by username works
        pub_resp = self.client.get("/api/v1/creators/indore_creator/")
        self.assertEqual(pub_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_resp.data["data"]["display_name"], "Rohan Eats Indore")

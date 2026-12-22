from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import activate_mode
from apps.cities.models import City, Country, State
from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile

User = get_user_model()


class AnalyticsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.creator_user = User.objects.create_user(mobile_number="+919876550010")
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            display_name="Analytics Creator",
            city=self.city,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        activate_mode(self.creator_user, AccountModeChoices.CREATOR, switch=True)
        self.admin = User.objects.create_superuser(mobile_number="+919876550011")

    def test_creator_and_platform_analytics_and_admin_guard(self):
        self.client.force_authenticate(user=self.creator_user)
        c_resp = self.client.get("/api/v1/analytics/creator/")
        self.assertEqual(c_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(c_resp.data["data"]["portfolio_engagement"]["tracked"])

        p_forbidden = self.client.get("/api/v1/analytics/platform/")
        self.assertEqual(p_forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        p_ok = self.client.get("/api/v1/analytics/platform/")
        self.assertEqual(p_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(p_ok.data["data"]["published_creators"], 1)

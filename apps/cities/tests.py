from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State, UserSelectedCity

User = get_user_model()


class CityManagementTests(APITestCase):
    def setUp(self):
        self.india = Country.objects.create(name="India", code="IN", phone_code="+91", is_default=True)
        self.mp = State.objects.create(country=self.india, name="Madhya Pradesh", code="MP")
        self.indore = City.objects.create(
            name="Indore",
            slug="indore",
            state=self.mp,
            country=self.india,
            is_active=True,
            is_featured=True,
        )
        self.inactive_city = City.objects.create(
            name="TestInactive",
            slug="test-inactive",
            state=self.mp,
            country=self.india,
            is_active=False,
        )
        self.user = User.objects.create_user(mobile_number="+919876543230", is_mobile_verified=True)

    def test_list_search_and_detail_cities(self):
        list_resp = self.client.get("/api/v1/cities/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data["data"]), 1)
        self.assertEqual(list_resp.data["data"][0]["slug"], "indore")

        search_resp = self.client.get("/api/v1/cities/search/?q=Ind")
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search_resp.data["data"]), 1)

        detail_resp = self.client.get("/api/v1/cities/indore/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["data"]["name"], "Indore")

    def test_change_city_rejects_inactive_and_updates_active(self):
        self.client.force_authenticate(user=self.user)
        fail_resp = self.client.post("/api/v1/users/me/change-city/", {"city_slug": "test-inactive"})
        self.assertEqual(fail_resp.status_code, status.HTTP_400_BAD_REQUEST)

        ok_resp = self.client.post("/api/v1/users/me/change-city/", {"city_slug": "indore"})
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(
            UserSelectedCity.objects.filter(user=self.user, city=self.indore, is_current=True).exists()
        )

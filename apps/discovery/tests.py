from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.businesses.models import Business, BusinessCategory
from apps.cities.models import City, Country, State
from apps.common.models import PublicationStatusChoices
from apps.places.models import Place, PlaceCategory
from apps.profiles.models import PersonalProfile

User = get_user_model()


class DiscoveryAndSearchTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN", phone_code="+91")
        self.state = State.objects.create(country=self.country, name="Madhya Pradesh", code="MP")
        self.city = City.objects.create(
            name="Indore", slug="indore", state=self.state, country=self.country, is_featured=True
        )
        self.place_cat = PlaceCategory.objects.create(name="Landmark", slug="landmark")
        self.biz_cat = BusinessCategory.objects.create(name="Restaurant", slug="restaurant")
        self.user = User.objects.create_user(mobile_number="+919876500030")
        PersonalProfile.objects.create(user=self.user, username="explorer1", full_name="Explorer", selected_city=self.city)

        Place.objects.create(
            name="Rajwada Palace",
            slug="rajwada-palace",
            category=self.place_cat,
            city=self.city,
            area="Rajwada",
            publication_status=PublicationStatusChoices.PUBLISHED,
            is_trending=True,
        )
        Business.objects.create(
            name="Vijay Nagar Poha House",
            slug="vijay-nagar-poha",
            category=self.biz_cat,
            city=self.city,
            area="Vijay Nagar",
            owner=self.user,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )

    def test_home_dashboard_and_explore_endpoints(self):
        self.client.force_authenticate(user=self.user)
        home = self.client.get("/api/v1/home/")
        self.assertEqual(home.status_code, status.HTTP_200_OK)
        self.assertEqual(home.data["data"]["selected_city"]["slug"], "indore")
        self.assertEqual(len(home.data["data"]["trending_places"]), 1)
        self.assertEqual(len(home.data["data"]["popular_businesses"]), 1)
        self.assertEqual(home.data["data"]["upcoming_events"], [])

        explore_places = self.client.get("/api/v1/explore/places/?city=indore&area=Rajwada")
        self.assertEqual(explore_places.status_code, status.HTTP_200_OK)
        self.assertEqual(len(explore_places.data["data"]), 1)

        explore_biz = self.client.get("/api/v1/explore/businesses/?city=indore&category=restaurant")
        self.assertEqual(explore_biz.status_code, status.HTTP_200_OK)
        self.assertEqual(len(explore_biz.data["data"]), 1)

    def test_global_search_and_recent_history(self):
        self.client.force_authenticate(user=self.user)
        search = self.client.get("/api/v1/search/?q=Rajwada&city=indore")
        self.assertEqual(search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search.data["data"]["results"]["places"]), 1)

        recent = self.client.get("/api/v1/search/recent/")
        self.assertEqual(recent.status_code, status.HTTP_200_OK)
        self.assertEqual(recent.data["data"][0]["query"], "Rajwada")

        cleared = self.client.delete("/api/v1/search/recent/")
        self.assertEqual(cleared.status_code, status.HTTP_200_OK)
        self.assertEqual(cleared.data["data"]["deleted_count"], 1)

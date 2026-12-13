from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.common.models import PublicationStatusChoices
from apps.places.models import Place, PlaceCategory

User = get_user_model()


class PlacesTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN", phone_code="+91")
        self.state = State.objects.create(country=self.country, name="Madhya Pradesh", code="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.cat = PlaceCategory.objects.create(name="Food Street", slug="food-street")
        self.place = Place.objects.create(
            name="Sarafa Bazaar",
            slug="sarafa-bazaar",
            category=self.cat,
            city=self.city,
            area="Sarafa",
            publication_status=PublicationStatusChoices.PUBLISHED,
            is_trending=True,
        )
        self.draft_place = Place.objects.create(
            name="Hidden Spot",
            slug="hidden-spot",
            category=self.cat,
            city=self.city,
            publication_status=PublicationStatusChoices.DRAFT,
        )
        self.regular_user = User.objects.create_user(mobile_number="+919876500001")
        self.admin_user = User.objects.create_superuser(mobile_number="+919876500002")

    def test_list_trending_and_related_places(self):
        resp = self.client.get("/api/v1/places/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["data"]), 1)

        trend = self.client.get("/api/v1/places/trending/?city=indore")
        self.assertEqual(trend.status_code, status.HTTP_200_OK)
        self.assertEqual(trend.data["data"][0]["slug"], "sarafa-bazaar")

        detail = self.client.get("/api/v1/places/sarafa-bazaar/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

    def test_ordinary_user_cannot_create_place_but_admin_can(self):
        self.client.force_authenticate(user=self.regular_user)
        fail = self.client.post(
            "/api/v1/places/",
            {"name": "Chhappan", "category": str(self.cat.id), "city": str(self.city.id)},
        )
        self.assertEqual(fail.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin_user)
        ok = self.client.post(
            "/api/v1/places/",
            {
                "name": "Chhappan Dukan",
                "category": str(self.cat.id),
                "city": str(self.city.id),
                "area": "Palasia",
                "publication_status": "published",
            },
        )
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED)

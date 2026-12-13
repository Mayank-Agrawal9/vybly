from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.common.models import PublicationStatusChoices
from apps.places.models import Place, PlaceCategory

User = get_user_model()


class SavedItemsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.cat = PlaceCategory.objects.create(name="Park", slug="park")
        self.place = Place.objects.create(
            name="Meghdoot Garden",
            slug="meghdoot-garden",
            category=self.cat,
            city=self.city,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        self.user = User.objects.create_user(mobile_number="+919876510010")

    def test_save_prevent_duplicate_list_and_delete(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.post(
            "/api/v1/saved-items/",
            {"item_type": "place", "item_id": str(self.place.id)},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        saved_id = resp.data["data"]["id"]

        dup = self.client.post(
            "/api/v1/saved-items/",
            {"item_type": "place", "item_id": str(self.place.id)},
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        lst = self.client.get("/api/v1/saved-items/?item_type=place")
        self.assertEqual(len(lst.data["data"]), 1)

        rem = self.client.delete(f"/api/v1/saved-items/{saved_id}/")
        self.assertEqual(rem.status_code, status.HTTP_200_OK)

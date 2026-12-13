from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.businesses.models import BusinessCategory
from apps.cities.models import City, Country, State

User = get_user_model()


class BusinessManagementTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN", phone_code="+91")
        self.state = State.objects.create(country=self.country, name="Madhya Pradesh", code="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.cat = BusinessCategory.objects.create(name="Cafe", slug="cafe")
        self.owner = User.objects.create_user(mobile_number="+919876500010", is_mobile_verified=True)
        self.other = User.objects.create_user(mobile_number="+919876500011", is_mobile_verified=True)

    def test_business_self_service_workflow_permissions_and_dashboard(self):
        self.client.force_authenticate(user=self.owner)
        create_resp = self.client.post(
            "/api/v1/businesses/",
            {
                "name": "Indore Brew Lab",
                "category": str(self.cat.id),
                "city": str(self.city.id),
                "area": "Vijay Nagar",
                "description": "Specialty coffee",
            },
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        biz_id = create_resp.data["data"]["id"]
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.active_mode, AccountModeChoices.BUSINESS)

        # Non-member cannot edit or publish
        self.client.force_authenticate(user=self.other)
        self.client.post("/api/v1/modes/switch/", {"mode": "personal"})
        unauth_pub = self.client.post(f"/api/v1/businesses/{biz_id}/publish/")
        self.assertEqual(unauth_pub.status_code, status.HTTP_403_FORBIDDEN)

        # Owner in personal mode cannot edit/publish until switching back to business mode
        self.client.force_authenticate(user=self.owner)
        self.client.post("/api/v1/modes/switch/", {"mode": "personal"})
        wrong_mode = self.client.post(f"/api/v1/businesses/{biz_id}/publish/")
        self.assertEqual(wrong_mode.status_code, status.HTTP_403_FORBIDDEN)

        # Switch back to business mode and publish
        self.client.post("/api/v1/modes/switch/", {"mode": "business"})
        pub_resp = self.client.post(f"/api/v1/businesses/{biz_id}/publish/")
        self.assertEqual(pub_resp.status_code, status.HTTP_200_OK)

        # Create business post & offer
        post_resp = self.client.post(
            f"/api/v1/businesses/{biz_id}/posts/",
            {"title": "Weekend Brew", "content": "Fresh pour-overs"},
        )
        self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(post_resp.data["data"]["is_promotional"])

        now = timezone.now()
        offer_resp = self.client.post(
            f"/api/v1/businesses/{biz_id}/offers/",
            {
                "title": "20% Off Morning Coffee",
                "description": "Valid 8AM-11AM",
                "valid_from": now.isoformat(),
                "valid_until": (now + timedelta(days=7)).isoformat(),
            },
        )
        self.assertEqual(offer_resp.status_code, status.HTTP_201_CREATED)

        # Other user follows & sends enquiry
        self.client.force_authenticate(user=self.other)
        follow_resp = self.client.post(f"/api/v1/businesses/{biz_id}/follow/")
        self.assertEqual(follow_resp.status_code, status.HTTP_201_CREATED)
        enq_resp = self.client.post(
            f"/api/v1/businesses/{biz_id}/enquiries/",
            {"subject": "Group booking", "message": "Table for 6?"},
        )
        self.assertEqual(enq_resp.status_code, status.HTTP_201_CREATED)

        # Owner checks dashboard
        self.client.force_authenticate(user=self.owner)
        dash = self.client.get(f"/api/v1/businesses/{biz_id}/dashboard/")
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertEqual(dash.data["data"]["followers_count"], 1)
        self.assertEqual(dash.data["data"]["total_enquiries_count"], 1)
        self.assertEqual(dash.data["data"]["active_offers_count"], 1)

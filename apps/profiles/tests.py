from datetime import date, timedelta

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.profiles.models import PersonalProfile, ProfileVisibilityChoices

User = get_user_model()


class PersonalProfileTests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(mobile_number="+919876543240", is_mobile_verified=True)
        self.user2 = User.objects.create_user(mobile_number="+919876543241", is_mobile_verified=True)
        PersonalProfile.objects.create(user=self.user1, username="indore_foodie", full_name="Aarav")
        PersonalProfile.objects.create(user=self.user2, username="cafe_hopper", full_name="Diya")

    def test_update_profile_and_username_uniqueness(self):
        self.client.force_authenticate(user=self.user1)
        resp = self.client.patch(
            "/api/v1/users/me/profile/",
            {"bio": "Exploring Sarafa", "area": "Vijay Nagar"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["area"], "Vijay Nagar")

        dup = self.client.patch(
            "/api/v1/users/me/profile/",
            {"username": "CAFE_HOPPER"},
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        future_dob = self.client.patch(
            "/api/v1/users/me/profile/",
            {"date_of_birth": (date.today() + timedelta(days=5)).isoformat()},
        )
        self.assertEqual(future_dob.status_code, status.HTTP_400_BAD_REQUEST)

    def test_public_profile_hides_sensitive_fields_and_respects_privacy(self):
        self.client.force_authenticate(user=self.user2)
        pub = self.client.get("/api/v1/users/indore_foodie/")
        self.assertEqual(pub.status_code, status.HTTP_200_OK)
        self.assertNotIn("mobile_number", pub.data["data"])
        self.assertNotIn("date_of_birth", pub.data["data"])

        # Switch user1 to private
        PersonalProfile.objects.filter(user=self.user1).update(
            profile_visibility=ProfileVisibilityChoices.PRIVATE
        )
        priv_resp = self.client.get("/api/v1/users/indore_foodie/")
        self.assertEqual(priv_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Owner can still view own profile
        self.client.force_authenticate(user=self.user1)
        owner_resp = self.client.get("/api/v1/users/indore_foodie/")
        self.assertEqual(owner_resp.status_code, status.HTTP_200_OK)

    def test_settings_update_controls_activity_visibility(self):
        self.client.force_authenticate(user=self.user1)
        resp = self.client.patch("/api/v1/users/me/settings/", {"show_activity_publicly": False})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.user2)
        act = self.client.get("/api/v1/users/indore_foodie/activity/")
        self.assertEqual(act.status_code, status.HTTP_403_FORBIDDEN)

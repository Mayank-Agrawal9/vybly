from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import ensure_personal_mode

User = get_user_model()


class AccountModesTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(mobile_number="+919876543220", is_mobile_verified=True)
        ensure_personal_mode(self.user)
        self.client.force_authenticate(user=self.user)

    def test_personal_mode_active_by_default(self):
        resp = self.client.get("/api/v1/modes/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["current_mode"], AccountModeChoices.PERSONAL)
        modes = {m["mode"]: m for m in resp.data["data"]["modes"]}
        self.assertTrue(modes["personal"]["is_activated"])
        self.assertFalse(modes["creator"]["is_eligible"])
        self.assertFalse(modes["business"]["is_eligible"])

    def test_cannot_activate_creator_or_business_without_setup(self):
        resp1 = self.client.post("/api/v1/modes/activate/", {"mode": "creator"})
        self.assertEqual(resp1.status_code, status.HTTP_400_BAD_REQUEST)
        resp2 = self.client.post("/api/v1/modes/activate/", {"mode": "business"})
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_switch_to_unactivated_mode(self):
        resp = self.client.post("/api/v1/modes/switch/", {"mode": "creator"})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_account_deletion_request(self):
        resp = self.client.post("/api/v1/accounts/delete-request/", {"reason": "Taking a break"})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        dup = self.client.post("/api/v1/accounts/delete-request/", {"reason": "Again"})
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

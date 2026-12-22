from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.notifications.services import create_notification

User = get_user_model()


class NotificationsTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(mobile_number="+919876540001")
        self.actor = User.objects.create_user(mobile_number="+919876540002")

    def test_notifications_list_unread_read_and_preferences(self):
        n1 = create_notification(
            recipient=self.user,
            actor=self.actor,
            category="follow",
            title="New follower",
            body="Started following you.",
            reference_type="user",
            reference_id=self.actor.id,
        )
        create_notification(
            recipient=self.user,
            actor=self.actor,
            category="city_activity",
            title="Indore weekend highlight",
        )

        self.client.force_authenticate(user=self.user)
        unread = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(unread.status_code, status.HTTP_200_OK)
        self.assertEqual(unread.data["data"]["unread_count"], 2)

        mark_one = self.client.post(f"/api/v1/notifications/{n1.id}/read/")
        self.assertEqual(mark_one.status_code, status.HTTP_200_OK)
        self.assertTrue(mark_one.data["data"]["is_read"])

        mark_all = self.client.post("/api/v1/notifications/read-all/")
        self.assertEqual(mark_all.data["data"]["marked_read_count"], 1)

        prefs = self.client.patch("/api/v1/notifications/preferences/", {"push_enabled": False}, format="json")
        self.assertEqual(prefs.status_code, status.HTTP_200_OK)
        self.assertFalse(prefs.data["data"]["push_enabled"])

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from firebase_admin import messaging as fcm_messaging
from rest_framework import status
from rest_framework.test import APITestCase

from apps.notifications.models import NotificationDevice, NotificationPreference
from apps.notifications.providers import FirebasePushProvider
from apps.notifications.services import create_notification
from apps.notifications.tasks import dispatch_notification_task

User = get_user_model()


class NotificationsTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(mobile_number="+919876540001")
        self.actor = User.objects.create_user(mobile_number="+919876540002")
        self.admin = User.objects.create_superuser(mobile_number="+919876540003")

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

        prefs = self.client.patch(
            "/api/v1/notifications/preferences/", {"push_enabled": False}, format="json"
        )
        self.assertEqual(prefs.status_code, status.HTTP_200_OK)
        self.assertFalse(prefs.data["data"]["push_enabled"])

    def test_fcm_device_registration_transfer_and_unregister(self):
        self.client.force_authenticate(user=self.user)
        reg = self.client.post(
            "/api/v1/notifications/devices/",
            {
                "device_token": "fcm-token-abc-123",
                "platform": "android",
                "device_name": "Pixel 9",
                "app_version": "1.2.0",
            },
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        device_id = reg.data["data"]["id"]

        # Same physical device logged in by actor transfers ownership cleanly
        self.client.force_authenticate(user=self.actor)
        reg2 = self.client.post(
            "/api/v1/notifications/devices/",
            {"device_token": "fcm-token-abc-123", "platform": "android"},
        )
        self.assertEqual(reg2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reg2.data["data"]["id"], device_id)
        self.assertEqual(NotificationDevice.objects.get(id=device_id).user_id, self.actor.id)

        unreg = self.client.post(
            "/api/v1/notifications/devices/unregister/",
            {"device_token": "fcm-token-abc-123"},
        )
        self.assertEqual(unreg.status_code, status.HTTP_200_OK)
        self.assertEqual(unreg.data["data"]["deactivated_count"], 1)
        self.assertFalse(NotificationDevice.objects.get(id=device_id).is_active)

    @override_settings(
        PUSH_PROVIDER="apps.notifications.providers.FirebasePushProvider",
        CELERY_TASK_ALWAYS_EAGER=True,
    )
    @patch("apps.notifications.providers.get_firebase_app", return_value=MagicMock())
    @patch("apps.notifications.providers.messaging.send_each_for_multicast")
    def test_firebase_push_delivery_and_stale_token_deactivation(self, mock_multicast, mock_app):
        d_valid = NotificationDevice.objects.create(
            user=self.user, device_token="valid-fcm-token", platform="ios", is_active=True
        )
        d_stale = NotificationDevice.objects.create(
            user=self.user, device_token="stale-fcm-token", platform="android", is_active=True
        )

        def _fake_multicast(message, app=None):
            responses = []
            success_count = 0
            failure_count = 0
            for tok in message.tokens:
                if tok == "stale-fcm-token":
                    failure_count += 1
                    responses.append(
                        SimpleNamespace(
                            success=False,
                            exception=fcm_messaging.UnregisteredError("Requested entity was not found."),
                        )
                    )
                else:
                    success_count += 1
                    responses.append(SimpleNamespace(success=True, exception=None))
            return SimpleNamespace(
                success_count=success_count,
                failure_count=failure_count,
                responses=responses,
            )

        mock_multicast.side_effect = _fake_multicast

        notif = create_notification(
            recipient=self.user,
            actor=self.actor,
            category="message",
            title="New message",
            body="See you at Chhappan!",
            reference_type="conversation",
            reference_id=self.actor.id,
        )
        result = dispatch_notification_task(str(notif.id))
        self.assertEqual(result["status"], "dispatched")
        self.assertEqual(result["push"]["success_count"], 1)
        self.assertEqual(result["push"]["deactivated_count"], 1)

        d_valid.refresh_from_db()
        d_stale.refresh_from_db()
        self.assertTrue(d_valid.is_active)
        self.assertFalse(d_stale.is_active)

        # Disabled push preference skips FCM call
        mock_multicast.reset_mock()
        NotificationPreference.objects.filter(user=self.user).update(push_enabled=False)
        dispatch_notification_task(str(notif.id))
        mock_multicast.assert_not_called()

    @override_settings(PUSH_PROVIDER="apps.notifications.providers.FirebasePushProvider")
    @patch("apps.notifications.providers.get_firebase_app", return_value=MagicMock())
    @patch("apps.notifications.providers.messaging.send", return_value="projects/shaharvibe/messages/1")
    @patch("apps.notifications.providers.messaging.send_each_for_multicast")
    def test_test_push_and_admin_broadcast_endpoints(self, mock_multicast, mock_topic_send, mock_app):
        NotificationDevice.objects.create(
            user=self.user, device_token="user-fcm-1", platform="android", is_active=True
        )
        mock_multicast.return_value = SimpleNamespace(
            success_count=1,
            failure_count=0,
            responses=[SimpleNamespace(success=True, exception=None)],
        )

        self.client.force_authenticate(user=self.user)
        test_push = self.client.post("/api/v1/notifications/test-push/", {"title": "Ping"})
        self.assertEqual(test_push.status_code, status.HTTP_200_OK)
        self.assertTrue(test_push.data["data"]["sent"])

        # Non-admin cannot broadcast
        forbidden = self.client.post(
            "/api/v1/admin-panel/notifications/broadcast/",
            {"topic": "city_indore", "title": "Weekend Market"},
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Admin can broadcast to topic and specific users
        self.client.force_authenticate(user=self.admin)
        ok_bcast = self.client.post(
            "/api/v1/admin-panel/notifications/broadcast/",
            {
                "topic": "city_indore",
                "user_ids": [str(self.user.id)],
                "title": "Indore Food Fest",
                "body": "Starts tonight at 6 PM!",
            },
            format="json",
        )
        self.assertEqual(ok_bcast.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_bcast.data["data"]["dispatched_users"], 1)
        mock_topic_send.assert_called_once()

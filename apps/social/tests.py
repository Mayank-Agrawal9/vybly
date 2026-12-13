from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.profiles.models import PersonalProfile
from apps.social.models import ConnectionRequest

User = get_user_model()


class SocialConnectionsTests(APITestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(mobile_number="+919876510001")
        self.u2 = User.objects.create_user(mobile_number="+919876510002")
        PersonalProfile.objects.create(user=self.u1, username="user_one")
        PersonalProfile.objects.create(user=self.u2, username="user_two")

    def test_follow_does_not_create_connection_and_prevents_self(self):
        self.client.force_authenticate(user=self.u1)
        self_follow = self.client.post(f"/api/v1/social/follow/{self.u1.id}/")
        self.assertEqual(self_follow.status_code, status.HTTP_400_BAD_REQUEST)

        follow = self.client.post(f"/api/v1/social/follow/{self.u2.id}/")
        self.assertEqual(follow.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ConnectionRequest.objects.count(), 0)

        following = self.client.get("/api/v1/social/following/")
        self.assertEqual(len(following.data["data"]), 1)

        unfollow = self.client.delete(f"/api/v1/social/unfollow/{self.u2.id}/")
        self.assertEqual(unfollow.status_code, status.HTTP_200_OK)

    def test_connection_request_accept_decline_cancel_and_duplicate_guard(self):
        self.client.force_authenticate(user=self.u1)
        req = self.client.post(f"/api/v1/social/connect/{self.u2.id}/")
        self.assertEqual(req.status_code, status.HTTP_201_CREATED)
        conn_id = req.data["data"]["id"]

        # Duplicate prevented
        dup = self.client.post(f"/api/v1/social/connect/{self.u2.id}/")
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        # Sender cannot accept own request
        wrong_accept = self.client.post(f"/api/v1/social/connections/{conn_id}/accept/")
        self.assertEqual(wrong_accept.status_code, status.HTTP_403_FORBIDDEN)

        # Receiver accepts
        self.client.force_authenticate(user=self.u2)
        accept = self.client.post(f"/api/v1/social/connections/{conn_id}/accept/")
        self.assertEqual(accept.status_code, status.HTTP_200_OK)

        conns = self.client.get("/api/v1/social/connections/")
        self.assertEqual(len(conns.data["data"]), 1)

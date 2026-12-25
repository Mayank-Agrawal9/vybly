from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.community.models import Post, PostModerationStatusChoices, PostTypeChoices
from apps.profiles.models import PersonalProfile
from apps.social.models import UserFollow

User = get_user_model()


class ModerationAndReportsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.u1 = User.objects.create_user(mobile_number="+919876550001")
        self.u2 = User.objects.create_user(mobile_number="+919876550002")
        self.admin = User.objects.create_superuser(mobile_number="+919876550003")
        PersonalProfile.objects.create(user=self.u1, username="mod_u1")
        PersonalProfile.objects.create(user=self.u2, username="mod_u2")
        self.post = Post.objects.create(
            author=self.u2,
            city=self.city,
            post_type=PostTypeChoices.COMMUNITY,
            content="Spammy promotional message",
        )

    def test_block_clears_follow_and_hides_profile_and_content(self):
        UserFollow.objects.create(follower=self.u1, following=self.u2)
        self.client.force_authenticate(user=self.u1)

        block_resp = self.client.post(f"/api/v1/users/{self.u2.id}/block/", {"reason": "Spam"})
        self.assertEqual(block_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(UserFollow.objects.filter(follower=self.u1, following=self.u2).exists())

        blocked_list = self.client.get("/api/v1/users/me/blocked/")
        self.assertEqual(len(blocked_list.data["data"]), 1)

        # Blocked user's profile returns 404
        prof = self.client.get("/api/v1/users/mod_u2/")
        self.assertEqual(prof.status_code, status.HTTP_404_NOT_FOUND)

        # Messaging blocked user is forbidden
        conv = self.client.post(
            "/api/v1/inbox/conversations/",
            {"participant_ids": [str(self.u2.id)]},
            format="json",
        )
        self.assertEqual(conv.status_code, status.HTTP_403_FORBIDDEN)

    def test_report_and_admin_moderation_workflow(self):
        self.client.force_authenticate(user=self.u1)
        rep = self.client.post(
            "/api/v1/reports/",
            {
                "target_type": "post",
                "target_id": str(self.post.id),
                "reason": "spam",
                "description": "Repeated spam",
            },
        )
        self.assertEqual(rep.status_code, status.HTTP_201_CREATED)
        report_id = rep.data["data"]["id"]

        # Ordinary user cannot access admin moderation API
        non_admin = self.client.post(
            f"/api/v1/admin-panel/reports/{report_id}/review/",
            {"action_type": "remove_post"},
        )
        self.assertEqual(non_admin.status_code, status.HTTP_403_FORBIDDEN)

        # Admin removes post via report review
        self.client.force_authenticate(user=self.admin)
        admin_rev = self.client.post(
            f"/api/v1/admin-panel/reports/{report_id}/review/",
            {"action_type": "remove_post", "reason": "Confirmed spam"},
        )
        self.assertEqual(admin_rev.status_code, status.HTTP_200_OK)
        self.post.refresh_from_db()
        self.assertEqual(self.post.moderation_status, PostModerationStatusChoices.REMOVED)

    def test_mute_and_visibility_settings_filter_posts_and_home(self):
        promo_post = Post.objects.create(
            author=self.u2,
            city=self.city,
            post_type=PostTypeChoices.COMMUNITY,
            title="Flash Sale",
            content="Promo deal",
            is_promotional=True,
        )
        keyword_post = Post.objects.create(
            author=self.u2,
            city=self.city,
            post_type=PostTypeChoices.COMMUNITY,
            title="Crypto hype",
            content="Blocked keyword test",
        )
        normal_post = Post.objects.create(
            author=self.u2,
            city=self.city,
            post_type=PostTypeChoices.COMMUNITY,
            title="Sarafa meetup",
            content="Normal post",
        )

        self.client.force_authenticate(user=self.u1)
        self.client.patch(
            "/api/v1/users/me/visibility-settings/",
            {"hide_promotional_posts": True, "restricted_keywords": ["crypto"]},
            format="json",
        )
        posts_resp = self.client.get("/api/v1/posts/")
        returned_ids = {p["id"] for p in posts_resp.data["data"]}
        self.assertNotIn(str(promo_post.id), returned_ids)
        self.assertNotIn(str(keyword_post.id), returned_ids)
        self.assertIn(str(normal_post.id), returned_ids)

        # Muting u2 hides u2's posts
        self.client.post(f"/api/v1/users/{self.u2.id}/mute/")
        posts_after_mute = self.client.get("/api/v1/posts/")
        self.assertEqual(len(posts_after_mute.data["data"]), 0)

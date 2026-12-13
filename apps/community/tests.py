from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City, Country, State
from apps.community.models import PostTypeChoices

User = get_user_model()


class CommunityPostsTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.user = User.objects.create_user(mobile_number="+919876510020")
        self.staff = User.objects.create_superuser(mobile_number="+919876510021")

    def test_post_lifecycle_and_editorial_city_news_guard(self):
        self.client.force_authenticate(user=self.user)
        fail_news = self.client.post(
            "/api/v1/posts/",
            {"city": str(self.city.id), "post_type": PostTypeChoices.CITY_NEWS, "content": "Metro update"},
        )
        self.assertEqual(fail_news.status_code, status.HTTP_403_FORBIDDEN)

        ok_post = self.client.post(
            "/api/v1/posts/",
            {"city": str(self.city.id), "post_type": PostTypeChoices.COMMUNITY, "content": "Best poha spot?"},
        )
        self.assertEqual(ok_post.status_code, status.HTTP_201_CREATED)
        post_id = ok_post.data["data"]["id"]

        like = self.client.post(f"/api/v1/posts/{post_id}/like/")
        self.assertEqual(like.status_code, status.HTTP_201_CREATED)
        self.assertEqual(like.data["data"]["likes_count"], 1)

        comment = self.client.post(f"/api/v1/posts/{post_id}/comments/", {"content": "Chhappan!"})
        self.assertEqual(comment.status_code, status.HTTP_201_CREATED)

        share = self.client.post(f"/api/v1/posts/{post_id}/share/", {"caption": "Must visit"})
        self.assertEqual(share.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=self.staff)
        ok_news = self.client.post(
            "/api/v1/posts/",
            {"city": str(self.city.id), "post_type": PostTypeChoices.CITY_NEWS, "content": "Indore Metro Phase 1"},
        )
        self.assertEqual(ok_news.status_code, status.HTTP_201_CREATED)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import activate_mode
from apps.businesses.models import Business, BusinessCategory, BusinessMember, BusinessMemberRoleChoices
from apps.cities.models import City, Country, State
from apps.common.models import PublicationStatusChoices
from apps.creators.models import CreatorProfile

User = get_user_model()


class CollaborationMarketplaceTests(APITestCase):
    def setUp(self):
        self.country = Country.objects.create(name="India", code="IN")
        self.state = State.objects.create(country=self.country, name="MP")
        self.city = City.objects.create(name="Indore", slug="indore", state=self.state, country=self.country)
        self.biz_cat = BusinessCategory.objects.create(name="Food", slug="food")

        self.biz_owner = User.objects.create_user(mobile_number="+919876520001")
        self.business = Business.objects.create(
            name="Sarafa Chai Co",
            slug="sarafa-chai-co",
            category=self.biz_cat,
            city=self.city,
            owner=self.biz_owner,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        BusinessMember.objects.create(
            business=self.business, user=self.biz_owner, role=BusinessMemberRoleChoices.OWNER
        )
        activate_mode(self.biz_owner, AccountModeChoices.BUSINESS, switch=True)

        self.creator_user = User.objects.create_user(mobile_number="+919876520002")
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            display_name="Indore Reels",
            city=self.city,
            publication_status=PublicationStatusChoices.PUBLISHED,
        )
        activate_mode(self.creator_user, AccountModeChoices.CREATOR, switch=True)

        self.regular_user = User.objects.create_user(mobile_number="+919876520003")

    def test_opportunity_application_transitions_and_invitations(self):
        self.client.force_authenticate(user=self.biz_owner)
        opp_resp = self.client.post(
            "/api/v1/collaborations/opportunities/",
            {
                "business": str(self.business.id),
                "city": str(self.city.id),
                "title": "Weekend Reel Collab",
                "description": "Shoot 2 food reels",
                "deliverables": "2 Instagram Reels",
                "compensation_type": "paid",
                "application_deadline": (timezone.now() + timedelta(days=5)).isoformat(),
                "status": "open",
            },
        )
        self.assertEqual(opp_resp.status_code, status.HTTP_201_CREATED)
        opp_id = opp_resp.data["data"]["id"]

        # Non-creator cannot apply
        self.client.force_authenticate(user=self.regular_user)
        non_creator_apply = self.client.post(
            f"/api/v1/collaborations/opportunities/{opp_id}/apply/",
            {"pitch": "Let me try"},
        )
        self.assertEqual(non_creator_apply.status_code, status.HTTP_403_FORBIDDEN)

        # Creator applies
        self.client.force_authenticate(user=self.creator_user)
        apply_resp = self.client.post(
            f"/api/v1/collaborations/opportunities/{opp_id}/apply/",
            {"pitch": "I have 50k local followers"},
        )
        self.assertEqual(apply_resp.status_code, status.HTTP_201_CREATED)
        app_id = apply_resp.data["data"]["id"]

        # Duplicate active application rejected
        dup_apply = self.client.post(
            f"/api/v1/collaborations/opportunities/{opp_id}/apply/",
            {"pitch": "Again"},
        )
        self.assertEqual(dup_apply.status_code, status.HTTP_400_BAD_REQUEST)

        # Creator cannot shortlist own application
        bad_shortlist = self.client.post(f"/api/v1/collaborations/applications/{app_id}/shortlist/")
        self.assertEqual(bad_shortlist.status_code, status.HTTP_403_FORBIDDEN)

        # Business views -> transitions submitted -> viewed, then shortlists, then accepts
        self.client.force_authenticate(user=self.biz_owner)
        view_resp = self.client.get(f"/api/v1/collaborations/applications/{app_id}/")
        self.assertEqual(view_resp.data["data"]["status"], "viewed")

        shortlist_resp = self.client.post(f"/api/v1/collaborations/applications/{app_id}/shortlist/")
        self.assertEqual(shortlist_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(shortlist_resp.data["data"]["status"], "shortlisted")

        accept_resp = self.client.post(f"/api/v1/collaborations/applications/{app_id}/accept/")
        self.assertEqual(accept_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(accept_resp.data["data"]["status"], "accepted")

        # Cannot withdraw after accepted
        self.client.force_authenticate(user=self.creator_user)
        bad_withdraw = self.client.post(f"/api/v1/collaborations/applications/{app_id}/withdraw/")
        self.assertEqual(bad_withdraw.status_code, status.HTTP_400_BAD_REQUEST)

        # Business sends invitation and creator accepts
        self.client.force_authenticate(user=self.biz_owner)
        inv_resp = self.client.post(
            "/api/v1/collaborations/invitations/",
            {
                "business": str(self.business.id),
                "opportunity": opp_id,
                "creator": str(self.creator.id),
                "message": "Would love to partner next month too!",
            },
        )
        self.assertEqual(inv_resp.status_code, status.HTTP_201_CREATED)
        inv_id = inv_resp.data["data"]["id"]

        self.client.force_authenticate(user=self.creator_user)
        acc_inv = self.client.post(f"/api/v1/collaborations/invitations/{inv_id}/accept/")
        self.assertEqual(acc_inv.status_code, status.HTTP_200_OK)
        self.assertEqual(acc_inv.data["data"]["status"], "accepted")

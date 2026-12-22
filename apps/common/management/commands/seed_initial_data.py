from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import AccountModeChoices
from apps.accounts.services import activate_mode, ensure_personal_mode
from apps.businesses.models import Business, BusinessCategory, BusinessMember, BusinessMemberRoleChoices, BusinessPageSettings
from apps.cities.models import City, CityArea, CityCategory, Country, State
from apps.collaborations.models import CollaborationCategory
from apps.common.models import PublicationStatusChoices, SocialPlatform
from apps.community.models import PostCategory
from apps.creators.models import CreatorAvailability, CreatorCategory, CreatorCategoryRelation, CreatorProfile
from apps.events.models import Event, EventCategory, EventOrganizer
from apps.moderation.models import CommunityGuidelines
from apps.places.models import Place, PlaceBusinessRelation, PlaceCategory
from apps.polls.models import Poll, PollOption
from apps.profiles.models import InterestTag, PersonalProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed initial cities (Indore, MP, India), all domain categories, guidelines, and illustrative sample data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-samples",
            action="store_true",
            help="Seed only cities and categories without illustrative sample records.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        india, _ = Country.objects.get_or_create(
            code="IN",
            defaults={
                "name": "India",
                "phone_code": "+91",
                "flag_emoji": "🇮🇳",
                "is_default": True,
                "is_active": True,
            },
        )
        mp, _ = State.objects.get_or_create(
            country=india,
            name="Madhya Pradesh",
            defaults={"code": "MP", "is_active": True},
        )
        emerging_cat, _ = CityCategory.objects.get_or_create(
            slug="emerging-metro",
            defaults={
                "name": "Emerging Metro",
                "description": "Fast-growing cultural and commercial city hubs.",
                "display_order": 1,
            },
        )
        CityCategory.objects.get_or_create(
            slug="heritage-city",
            defaults={
                "name": "Heritage City",
                "description": "Cities known for heritage, food, and local culture.",
                "display_order": 2,
            },
        )

        indore, _ = City.objects.get_or_create(
            slug="indore",
            defaults={
                "name": "Indore",
                "state": mp,
                "country": india,
                "category": emerging_cat,
                "timezone": "Asia/Kolkata",
                "description": "Cleanest city in India, celebrated for street food, cafes, startups, and local culture.",
                "is_active": True,
                "is_featured": True,
                "display_order": 1,
            },
        )

        for slug, name in [
            ("vijay-nagar", "Vijay Nagar"),
            ("palasia", "Palasia"),
            ("rajwada", "Rajwada"),
            ("sarafa-bazaar", "Sarafa Bazaar"),
            ("chhappan-dukan", "Chhappan Dukan"),
            ("bhawarkua", "Bhawarkua"),
            ("saket-nagar", "Saket Nagar"),
        ]:
            CityArea.objects.get_or_create(city=indore, slug=slug, defaults={"name": name, "is_active": True})

        for idx, (name, slug, base_url) in enumerate(
            [
                ("Instagram", "instagram", "https://instagram.com"),
                ("YouTube", "youtube", "https://youtube.com"),
                ("X / Twitter", "x", "https://x.com"),
                ("LinkedIn", "linkedin", "https://linkedin.com"),
                ("Website", "website", "https://"),
            ],
            start=1,
        ):
            SocialPlatform.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "base_url": base_url, "display_order": idx},
            )

        for idx, (slug, name) in enumerate(
            [
                ("street-food", "Street Food"),
                ("cafes", "Cafes & Coffee"),
                ("photography", "Photography"),
                ("live-music", "Live Music"),
                ("fitness", "Fitness & Running"),
                ("heritage-walks", "Heritage Walks"),
                ("startups", "Startups & Tech"),
                ("art-culture", "Art & Culture"),
            ],
            start=1,
        ):
            InterestTag.objects.get_or_create(slug=slug, defaults={"name": name, "display_order": idx})

        place_cats = {}
        for idx, (slug, name) in enumerate(
            [
                ("food-street", "Food Street"),
                ("heritage", "Heritage & Landmark"),
                ("parks", "Parks & Nature"),
                ("hangout-hub", "Hangout Hub"),
                ("art-space", "Art & Culture Space"),
            ],
            start=1,
        ):
            obj, _ = PlaceCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "display_order": idx}
            )
            place_cats[slug] = obj

        biz_cats = {}
        for idx, (slug, name) in enumerate(
            [
                ("cafe", "Cafe & Bakery"),
                ("restaurant", "Restaurant"),
                ("boutique", "Boutique & Fashion"),
                ("fitness-studio", "Fitness & Wellness"),
                ("coworking", "Coworking & Studio"),
            ],
            start=1,
        ):
            obj, _ = BusinessCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "display_order": idx}
            )
            biz_cats[slug] = obj

        creator_cats = {}
        for idx, (slug, name) in enumerate(
            [
                ("food", "Food"),
                ("travel", "Travel"),
                ("lifestyle", "Lifestyle"),
                ("fashion", "Fashion"),
                ("photography", "Photography"),
                ("video", "Video"),
                ("fitness", "Fitness"),
                ("music", "Music"),
                ("local-culture", "Local Culture"),
            ],
            start=1,
        ):
            obj, _ = CreatorCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "display_order": idx}
            )
            creator_cats[slug] = obj

        event_cats = {}
        for idx, (slug, name) in enumerate(
            [
                ("music-night", "Music & Nightlife"),
                ("food-festival", "Food & Tasting"),
                ("workshop", "Workshops & Talks"),
                ("fitness-run", "Fitness & Sports"),
                ("community-meetup", "Community Meetup"),
            ],
            start=1,
        ):
            obj, _ = EventCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "display_order": idx}
            )
            event_cats[slug] = obj

        for idx, (slug, name) in enumerate(
            [
                ("city-buzz", "City Buzz"),
                ("recommendations", "Recommendations"),
                ("events-recap", "Events Recap"),
                ("local-deals", "Local Deals"),
            ],
            start=1,
        ):
            PostCategory.objects.get_or_create(slug=slug, defaults={"name": name, "display_order": idx})

        for idx, (slug, name) in enumerate(
            [
                ("content-creation", "Content Creation"),
                ("store-launch", "Store Launch"),
                ("food-review", "Food Review"),
                ("event-coverage", "Event Coverage"),
            ],
            start=1,
        ):
            CollaborationCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "display_order": idx}
            )

        CommunityGuidelines.objects.get_or_create(
            version="1.0",
            defaults={
                "title": "ShaharVibe Community Guidelines",
                "content": (
                    "Treat local community members, creators, and businesses with respect. "
                    "Do not post spam, harassment, misinformation, or misleading promotions."
                ),
                "is_active": True,
                "published_at": timezone.now(),
            },
        )

        if not options["skip_samples"]:
            self._seed_sample_records(indore, place_cats, biz_cats, creator_cats, event_cats)

        self.stdout.write(self.style.SUCCESS("Seeded ShaharVibe initial data successfully."))

    def _seed_sample_records(self, indore, place_cats, biz_cats, creator_cats, event_cats):
        sample_user, _ = User.objects.get_or_create(
            mobile_number="+919000000001",
            defaults={"is_mobile_verified": True},
        )
        ensure_personal_mode(sample_user)
        PersonalProfile.objects.get_or_create(
            user=sample_user,
            defaults={
                "username": "indore_sample_host",
                "full_name": "[Sample] Indore Explorer",
                "selected_city": indore,
                "area": "Vijay Nagar",
                "bio": "Illustrative sample user account for Indore discovery.",
            },
        )

        sarafa, _ = Place.objects.get_or_create(
            slug="sample-sarafa-bazaar",
            defaults={
                "name": "[Sample] Sarafa Bazaar Night Food Street",
                "description": "Illustrative sample place: Indore's famous late-night street food market.",
                "category": place_cats["food-street"],
                "city": indore,
                "area": "Sarafa Bazaar",
                "address": "Sarafa Bazaar, Old Indore, Madhya Pradesh",
                "publication_status": PublicationStatusChoices.PUBLISHED,
                "is_trending": True,
                "is_featured": True,
                "published_at": timezone.now(),
            },
        )
        Place.objects.get_or_create(
            slug="sample-chhappan-dukan",
            defaults={
                "name": "[Sample] Chhappan Dukan",
                "description": "Illustrative sample place: 56 iconic food shops in New Palasia.",
                "category": place_cats["hangout-hub"],
                "city": indore,
                "area": "Chhappan Dukan",
                "address": "11 Bunglows, New Palasia, Indore",
                "publication_status": PublicationStatusChoices.PUBLISHED,
                "is_trending": True,
                "published_at": timezone.now(),
            },
        )

        biz, biz_created = Business.objects.get_or_create(
            slug="sample-malwa-coffee-roasters",
            defaults={
                "name": "[Sample] Malwa Coffee Roasters",
                "description": "Illustrative sample business page in Vijay Nagar, Indore.",
                "category": biz_cats["cafe"],
                "city": indore,
                "area": "Vijay Nagar",
                "full_address": "Scheme 54, Vijay Nagar, Indore",
                "owner": sample_user,
                "publication_status": PublicationStatusChoices.PUBLISHED,
                "published_at": timezone.now(),
            },
        )
        if biz_created:
            BusinessMember.objects.get_or_create(
                business=biz, user=sample_user, defaults={"role": BusinessMemberRoleChoices.OWNER}
            )
            BusinessPageSettings.objects.get_or_create(business=biz)
            activate_mode(sample_user, AccountModeChoices.BUSINESS, switch=False)
            PlaceBusinessRelation.objects.get_or_create(
                place=sarafa, business=biz, defaults={"relation_type": "partner"}
            )

        creator_user, _ = User.objects.get_or_create(
            mobile_number="+919000000002",
            defaults={"is_mobile_verified": True},
        )
        ensure_personal_mode(creator_user)
        PersonalProfile.objects.get_or_create(
            user=creator_user,
            defaults={
                "username": "sample_indore_creator",
                "full_name": "[Sample] Ananya Indore Lens",
                "selected_city": indore,
                "area": "Palasia",
            },
        )
        creator_prof, c_created = CreatorProfile.objects.get_or_create(
            user=creator_user,
            defaults={
                "display_name": "[Sample] Ananya Indore Lens",
                "bio": "Illustrative sample creator covering Indore cafes and heritage.",
                "city": indore,
                "collaboration_interests": "Cafe launches, street food trails",
                "publication_status": PublicationStatusChoices.PUBLISHED,
                "is_featured": True,
            },
        )
        if c_created:
            CreatorCategoryRelation.objects.get_or_create(
                creator=creator_prof, category=creator_cats["food"]
            )
            CreatorAvailability.objects.get_or_create(
                creator=creator_prof, defaults={"is_available_for_collaborations": True}
            )
            activate_mode(creator_user, AccountModeChoices.CREATOR, switch=False)

        now = timezone.now()
        event, ev_created = Event.objects.get_or_create(
            slug="sample-indore-sunday-heritage-walk",
            defaults={
                "title": "[Sample] Indore Sunday Heritage Walk",
                "description": "Illustrative sample event exploring Rajwada and old city architecture.",
                "category": event_cats["community-meetup"],
                "city": indore,
                "venue": "Rajwada Courtyard",
                "created_by": sample_user,
                "start_datetime": now + timedelta(days=3),
                "end_datetime": now + timedelta(days=3, hours=2),
                "capacity": 30,
                "publication_status": PublicationStatusChoices.PUBLISHED,
            },
        )
        if ev_created:
            EventOrganizer.objects.get_or_create(
                event=event, user=sample_user, defaults={"name": "[Sample] Indore Explorer"}
            )

        poll, poll_created = Poll.objects.get_or_create(
            city=indore,
            question="[Sample] What is your weekend vibe in Indore?",
            defaults={
                "description": "Illustrative sample Daily Vibe poll.",
                "starts_at": now - timedelta(hours=1),
                "expires_at": now + timedelta(days=1),
                "is_active": True,
            },
        )
        if poll_created:
            PollOption.objects.create(poll=poll, text="Midnight Sarafa food walk", display_order=1)
            PollOption.objects.create(poll=poll, text="Specialty coffee in Vijay Nagar", display_order=2)
            PollOption.objects.create(poll=poll, text="Morning walk at Meghdoot Garden", display_order=3)

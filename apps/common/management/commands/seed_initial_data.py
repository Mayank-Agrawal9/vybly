from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cities.models import City, CityArea, CityCategory, Country, State
from apps.common.models import SocialPlatform
from apps.profiles.models import InterestTag


class Command(BaseCommand):
    help = "Seed initial cities (Indore, MP, India), categories, social platforms, and interests."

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

        tier2_cat, _ = CityCategory.objects.get_or_create(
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
                "category": tier2_cat,
                "timezone": "Asia/Kolkata",
                "description": "Cleanest city in India, celebrated for street food, cafes, startups, and vibrant local culture.",
                "is_active": True,
                "is_featured": True,
                "display_order": 1,
            },
        )

        indore_areas = [
            ("vijay-nagar", "Vijay Nagar"),
            ("palasia", "Palasia"),
            ("rajwada", "Rajwada"),
            ("sarafa-bazaar", "Sarafa Bazaar"),
            ("chhappan-dukan", "Chhappan Dukan"),
            ("bhawarkua", "Bhawarkua"),
            ("lig-square", "LIG Square"),
            ("saket-nagar", "Saket Nagar"),
            ("rajaram-bazaar", "New Palasia"),
        ]
        for slug, name in indore_areas:
            CityArea.objects.get_or_create(
                city=indore,
                slug=slug,
                defaults={"name": name, "is_active": True},
            )

        platforms = [
            ("Instagram", "instagram", "https://instagram.com", 1),
            ("YouTube", "youtube", "https://youtube.com", 2),
            ("X / Twitter", "x", "https://x.com", 3),
            ("LinkedIn", "linkedin", "https://linkedin.com", 4),
            ("Website", "website", "https://", 5),
        ]
        for name, slug, base_url, order in platforms:
            SocialPlatform.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "base_url": base_url, "display_order": order},
            )

        interests = [
            ("street-food", "Street Food"),
            ("cafes", "Cafes & Coffee"),
            ("photography", "Photography"),
            ("live-music", "Live Music"),
            ("fitness", "Fitness & Running"),
            ("heritage-walks", "Heritage Walks"),
            ("startups", "Startups & Tech"),
            ("art-culture", "Art & Culture"),
        ]
        for idx, (slug, name) in enumerate(interests, start=1):
            InterestTag.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "display_order": idx},
            )

        self.stdout.write(self.style.SUCCESS("Seeded core Phase 2 data (Indore, MP, India)."))

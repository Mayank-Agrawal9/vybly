from django.contrib import admin

from apps.profiles.models import InterestTag, PersonalProfile, UserSocialLink


@admin.register(InterestTag)
class InterestTagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PersonalProfile)
class PersonalProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "username",
        "full_name",
        "selected_city",
        "profile_visibility",
        "is_onboarding_completed",
    )
    list_filter = ("profile_visibility", "selected_city", "is_onboarding_completed")
    search_fields = ("username", "full_name", "user__mobile_number")


@admin.register(UserSocialLink)
class UserSocialLinkAdmin(admin.ModelAdmin):
    list_display = ("profile", "platform", "url", "display_order")
    list_filter = ("platform",)

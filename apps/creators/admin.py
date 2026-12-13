from django.contrib import admin

from apps.creators.models import (
    CreatorAvailability,
    CreatorCategory,
    CreatorCategoryRelation,
    CreatorPortfolio,
    CreatorProfile,
    CreatorSocialLink,
)


@admin.register(CreatorCategory)
class CreatorCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


class CreatorCategoryInline(admin.TabularInline):
    model = CreatorCategoryRelation
    extra = 1


@admin.register(CreatorProfile)
class CreatorProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "city", "publication_status", "is_featured")
    list_filter = ("publication_status", "city", "is_featured")
    search_fields = ("display_name", "user__mobile_number", "user__personal_profile__username")
    inlines = [CreatorCategoryInline]


admin.site.register(CreatorPortfolio)
admin.site.register(CreatorSocialLink)
admin.site.register(CreatorAvailability)

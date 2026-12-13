from django.contrib import admin

from apps.businesses.models import (
    Business,
    BusinessCategory,
    BusinessEnquiry,
    BusinessFollow,
    BusinessImage,
    BusinessMember,
    BusinessOffer,
    BusinessOpeningHour,
    BusinessPageSettings,
    BusinessPost,
    BusinessSocialLink,
)


@admin.register(BusinessCategory)
class BusinessCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


class BusinessMemberInline(admin.TabularInline):
    model = BusinessMember
    extra = 0


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "category", "owner", "publication_status", "created_at")
    list_filter = ("publication_status", "city", "category")
    search_fields = ("name", "slug", "owner__mobile_number", "area")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [BusinessMemberInline]


admin.site.register(BusinessImage)
admin.site.register(BusinessOpeningHour)
admin.site.register(BusinessSocialLink)
admin.site.register(BusinessFollow)
admin.site.register(BusinessEnquiry)
admin.site.register(BusinessPost)
admin.site.register(BusinessOffer)
admin.site.register(BusinessPageSettings)

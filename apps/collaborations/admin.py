from django.contrib import admin

from apps.collaborations.models import (
    CollaborationActivity,
    CollaborationApplication,
    CollaborationCategory,
    CollaborationInvitation,
    CollaborationOpportunity,
)


@admin.register(CollaborationCategory)
class CollaborationCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(CollaborationOpportunity)
class CollaborationOpportunityAdmin(admin.ModelAdmin):
    list_display = ("title", "business", "city", "compensation_type", "status", "application_deadline")
    list_filter = ("status", "compensation_type", "city")
    search_fields = ("title", "business__name")


@admin.register(CollaborationApplication)
class CollaborationApplicationAdmin(admin.ModelAdmin):
    list_display = ("opportunity", "creator", "status", "created_at")
    list_filter = ("status",)


admin.site.register(CollaborationInvitation)
admin.site.register(CollaborationActivity)

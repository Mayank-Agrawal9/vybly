from django.contrib import admin

from apps.events.models import Event, EventCategory, EventImage, EventOrganizer, EventRSVP


@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "city", "category", "start_datetime", "capacity", "publication_status")
    list_filter = ("publication_status", "city", "category")
    search_fields = ("title", "venue", "description")
    prepopulated_fields = {"slug": ("title",)}


admin.site.register(EventImage)
admin.site.register(EventOrganizer)
admin.site.register(EventRSVP)

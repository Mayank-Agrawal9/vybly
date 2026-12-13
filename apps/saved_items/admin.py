from django.contrib import admin

from apps.saved_items.models import SavedItem


@admin.register(SavedItem)
class SavedItemAdmin(admin.ModelAdmin):
    list_display = ("user", "item_type", "created_at")
    list_filter = ("item_type",)
    search_fields = ("user__mobile_number",)

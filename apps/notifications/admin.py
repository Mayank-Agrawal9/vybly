from django.contrib import admin

from apps.notifications.models import (
    Notification,
    NotificationDevice,
    NotificationPreference,
)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "category", "title", "is_read", "created_at")
    list_filter = ("category", "is_read")
    search_fields = ("title", "body", "recipient__mobile_number")


admin.site.register(NotificationPreference)
admin.site.register(NotificationDevice)

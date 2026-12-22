from django.contrib import admin

from apps.reports.models import ContentReport


@admin.register(ContentReport)
class ContentReportAdmin(admin.ModelAdmin):
    list_display = ("id", "target_type", "reason", "status", "reporter", "created_at")
    list_filter = ("status", "target_type", "reason")
    search_fields = ("description", "reporter__mobile_number")

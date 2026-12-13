from django.contrib import admin

from apps.plans.models import Plan, PlanJoinRequest, PlanParticipant


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("title", "host", "city", "scheduled_at", "participant_limit", "visibility", "status")
    list_filter = ("visibility", "status", "city")
    search_fields = ("title", "description", "area")


admin.site.register(PlanParticipant)
admin.site.register(PlanJoinRequest)

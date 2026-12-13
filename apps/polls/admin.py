from django.contrib import admin

from apps.polls.models import Poll, PollOption, PollVote


class PollOptionInline(admin.TabularInline):
    model = PollOption
    extra = 2


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "city", "starts_at", "expires_at", "is_active")
    list_filter = ("city", "is_active")
    inlines = [PollOptionInline]


admin.site.register(PollVote)

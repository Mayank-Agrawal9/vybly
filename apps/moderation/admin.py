from django.contrib import admin

from apps.moderation.models import (
    CommunityGuidelines,
    ContentVisibilitySettings,
    ModerationAction,
    UserBlock,
    UserMute,
)


@admin.register(CommunityGuidelines)
class CommunityGuidelinesAdmin(admin.ModelAdmin):
    list_display = ("version", "title", "is_active", "published_at")


admin.site.register(UserBlock)
admin.site.register(UserMute)
admin.site.register(ModerationAction)
admin.site.register(ContentVisibilitySettings)

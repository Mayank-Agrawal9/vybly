from django.contrib import admin

from apps.social.models import ConnectionRequest, UserFollow


@admin.register(UserFollow)
class UserFollowAdmin(admin.ModelAdmin):
    list_display = ("follower", "following", "created_at")
    search_fields = ("follower__mobile_number", "following__mobile_number")


@admin.register(ConnectionRequest)
class ConnectionRequestAdmin(admin.ModelAdmin):
    list_display = ("sender", "receiver", "status", "responded_at", "created_at")
    list_filter = ("status",)
    search_fields = ("sender__mobile_number", "receiver__mobile_number")

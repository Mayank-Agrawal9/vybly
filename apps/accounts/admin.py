from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import AccountDeletionRequest, User, UserAccountMode


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "mobile_number",
        "active_mode",
        "is_mobile_verified",
        "is_active",
        "is_staff",
        "is_suspended",
        "created_at",
    )
    list_filter = ("active_mode", "is_mobile_verified", "is_email_verified", "is_active", "is_staff", "is_suspended")
    search_fields = ("mobile_number", "email")
    ordering = ("-created_at",)
    fieldsets = (
        (None, {"fields": ("mobile_number", "password", "email")}),
        ("Mode & Verification", {"fields": ("active_mode", "is_mobile_verified", "is_email_verified")}),
        ("Status & Moderation", {"fields": ("is_active", "is_suspended", "suspended_reason", "suspended_at")}),
        ("Permissions", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("mobile_number", "password1", "password2")}),
    )


@admin.register(UserAccountMode)
class UserAccountModeAdmin(admin.ModelAdmin):
    list_display = ("user", "mode", "is_active", "activated_at")
    list_filter = ("mode", "is_active")
    search_fields = ("user__mobile_number",)


@admin.register(AccountDeletionRequest)
class AccountDeletionRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "created_at", "processed_at")
    list_filter = ("status",)
    search_fields = ("user__mobile_number", "reason")

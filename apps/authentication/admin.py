from django.contrib import admin

from apps.authentication.models import OTPVerification


@admin.register(OTPVerification)
class OTPVerificationAdmin(admin.ModelAdmin):
    list_display = (
        "mobile_number",
        "purpose",
        "attempts",
        "is_verified",
        "is_active",
        "expires_at",
        "created_at",
    )
    list_filter = ("purpose", "is_verified", "is_active")
    search_fields = ("mobile_number",)
    readonly_fields = ("otp_hash", "verified_at", "ip_address", "user_agent")

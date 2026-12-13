from django.contrib import admin

from apps.cities.models import City, CityArea, CityCategory, Country, State, UserSelectedCity


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "phone_code", "is_default", "is_active")
    list_filter = ("is_active", "is_default")
    search_fields = ("name", "code")


@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "code", "is_active")
    list_filter = ("country", "is_active")
    search_fields = ("name", "country__name")


@admin.register(CityCategory)
class CityCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "state", "country", "is_active", "is_featured", "display_order")
    list_filter = ("is_active", "is_featured", "country", "state")
    search_fields = ("name", "slug", "state__name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(CityArea)
class CityAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "is_active")
    list_filter = ("city", "is_active")
    search_fields = ("name", "city__name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(UserSelectedCity)
class UserSelectedCityAdmin(admin.ModelAdmin):
    list_display = ("user", "city", "is_current", "selected_at")
    list_filter = ("is_current", "city")
    search_fields = ("user__mobile_number", "city__name")

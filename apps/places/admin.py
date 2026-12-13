from django.contrib import admin

from apps.places.models import (
    Place,
    PlaceBusinessRelation,
    PlaceCategory,
    PlaceImage,
    PlaceOpeningHour,
)


@admin.register(PlaceCategory)
class PlaceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


class PlaceImageInline(admin.TabularInline):
    model = PlaceImage
    extra = 1


class PlaceOpeningHourInline(admin.TabularInline):
    model = PlaceOpeningHour
    extra = 0


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "category", "area", "publication_status", "is_trending", "is_featured")
    list_filter = ("publication_status", "city", "category", "is_trending", "is_featured")
    search_fields = ("name", "slug", "area", "address")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [PlaceImageInline, PlaceOpeningHourInline]


@admin.register(PlaceBusinessRelation)
class PlaceBusinessRelationAdmin(admin.ModelAdmin):
    list_display = ("place", "business", "relation_type")
    list_filter = ("relation_type",)

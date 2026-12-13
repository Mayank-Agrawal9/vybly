from django.contrib import admin

from apps.search.models import RecentSearch, SearchSuggestion


@admin.register(RecentSearch)
class RecentSearchAdmin(admin.ModelAdmin):
    list_display = ("user", "query", "city", "created_at")
    search_fields = ("query", "user__mobile_number")


@admin.register(SearchSuggestion)
class SearchSuggestionAdmin(admin.ModelAdmin):
    list_display = ("query", "city", "category_type", "popularity_score", "is_active")
    list_filter = ("city", "category_type", "is_active")

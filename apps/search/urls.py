from django.urls import path

from apps.search.views import GlobalSearchAPIView, RecentSearchAPIView, SearchSuggestionsAPIView

urlpatterns = [
    path("search/", GlobalSearchAPIView.as_view(), name="global-search"),
    path("search/suggestions/", SearchSuggestionsAPIView.as_view(), name="search-suggestions"),
    path("search/recent/", RecentSearchAPIView.as_view(), name="search-recent"),
]

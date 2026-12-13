from django.urls import path

from apps.saved_items.views import SavedItemDeleteAPIView, SavedItemListCreateAPIView

urlpatterns = [
    path("saved-items/", SavedItemListCreateAPIView.as_view(), name="saved-items-list-create"),
    path("saved-items/<uuid:id>/", SavedItemDeleteAPIView.as_view(), name="saved-items-delete"),
]

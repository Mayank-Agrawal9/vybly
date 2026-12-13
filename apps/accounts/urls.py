from django.urls import path

from apps.accounts.views import (
    AccountDeletionRequestAPIView,
    ActivateModeAPIView,
    CurrentModeAPIView,
    ModesListAPIView,
    SwitchModeAPIView,
)

urlpatterns = [
    path("modes/", ModesListAPIView.as_view(), name="modes-list"),
    path("modes/activate/", ActivateModeAPIView.as_view(), name="modes-activate"),
    path("modes/switch/", SwitchModeAPIView.as_view(), name="modes-switch"),
    path("modes/current/", CurrentModeAPIView.as_view(), name="modes-current"),
    path("accounts/delete-request/", AccountDeletionRequestAPIView.as_view(), name="account-delete-request"),
]

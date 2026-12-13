from django.urls import path

from apps.collaborations.views import (
    ApplicationAcceptAPIView,
    ApplicationDeclineAPIView,
    ApplicationDetailAPIView,
    ApplicationListAPIView,
    ApplicationShortlistAPIView,
    ApplicationWithdrawAPIView,
    ApplyToOpportunityAPIView,
    CollaborationCategoryListAPIView,
    InvitationAcceptAPIView,
    InvitationDeclineAPIView,
    InvitationListCreateAPIView,
    OpportunityDetailUpdateAPIView,
    OpportunityListCreateAPIView,
)

urlpatterns = [
    path("collaborations/categories/", CollaborationCategoryListAPIView.as_view(), name="collab-categories"),
    path("collaborations/opportunities/", OpportunityListCreateAPIView.as_view(), name="collab-opportunities"),
    path("collaborations/opportunities/<uuid:id>/", OpportunityDetailUpdateAPIView.as_view(), name="collab-opportunity-detail"),
    path("collaborations/opportunities/<uuid:id>/apply/", ApplyToOpportunityAPIView.as_view(), name="collab-opportunity-apply"),
    path("collaborations/applications/", ApplicationListAPIView.as_view(), name="collab-applications"),
    path("collaborations/applications/<uuid:id>/", ApplicationDetailAPIView.as_view(), name="collab-application-detail"),
    path("collaborations/applications/<uuid:id>/shortlist/", ApplicationShortlistAPIView.as_view(), name="collab-application-shortlist"),
    path("collaborations/applications/<uuid:id>/accept/", ApplicationAcceptAPIView.as_view(), name="collab-application-accept"),
    path("collaborations/applications/<uuid:id>/decline/", ApplicationDeclineAPIView.as_view(), name="collab-application-decline"),
    path("collaborations/applications/<uuid:id>/withdraw/", ApplicationWithdrawAPIView.as_view(), name="collab-application-withdraw"),
    path("collaborations/invitations/", InvitationListCreateAPIView.as_view(), name="collab-invitations"),
    path("collaborations/invitations/<uuid:id>/accept/", InvitationAcceptAPIView.as_view(), name="collab-invitation-accept"),
    path("collaborations/invitations/<uuid:id>/decline/", InvitationDeclineAPIView.as_view(), name="collab-invitation-decline"),
]

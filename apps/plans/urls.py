from django.urls import path

from apps.plans.views import (
    PlanAcceptRequestAPIView,
    PlanCancelAPIView,
    PlanDeclineRequestAPIView,
    PlanDetailUpdateAPIView,
    PlanJoinAPIView,
    PlanLeaveAPIView,
    PlanListCreateAPIView,
)

urlpatterns = [
    path("plans/", PlanListCreateAPIView.as_view(), name="plan-list-create"),
    path("plans/<uuid:id>/", PlanDetailUpdateAPIView.as_view(), name="plan-detail-update"),
    path("plans/<uuid:id>/join/", PlanJoinAPIView.as_view(), name="plan-join"),
    path("plans/<uuid:id>/accept-request/", PlanAcceptRequestAPIView.as_view(), name="plan-accept-request"),
    path("plans/<uuid:id>/decline-request/", PlanDeclineRequestAPIView.as_view(), name="plan-decline-request"),
    path("plans/<uuid:id>/leave/", PlanLeaveAPIView.as_view(), name="plan-leave"),
    path("plans/<uuid:id>/cancel/", PlanCancelAPIView.as_view(), name="plan-cancel"),
]

from django.urls import path

from apps.reports.views import MyReportsListAPIView, ReportCreateAPIView

urlpatterns = [
    path("reports/", ReportCreateAPIView.as_view(), name="reports-create"),
    path("reports/my-reports/", MyReportsListAPIView.as_view(), name="reports-my-list"),
]

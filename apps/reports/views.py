from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.reports.models import ContentReport
from apps.reports.serializers import ContentReportCreateSerializer, ContentReportSerializer
from apps.reports.services import create_content_report


class ReportCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ContentReportCreateSerializer, summary="Submit a content or user report")
    def post(self, request):
        serializer = ContentReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        report = create_content_report(
            reporter=request.user,
            target_type=data["target_type"],
            target_id=data["target_id"],
            reason=data["reason"],
            description=data.get("description", ""),
        )
        return success_response(
            data=ContentReportSerializer(report).data,
            message="Report submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class MyReportsListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = ContentReportSerializer

    def get_queryset(self):
        return ContentReport.objects.filter(reporter=self.request.user)

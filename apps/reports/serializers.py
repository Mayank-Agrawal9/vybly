from rest_framework import serializers

from apps.reports.models import ContentReport, ReportReasonChoices, ReportTargetTypeChoices


class ContentReportCreateSerializer(serializers.Serializer):
    target_type = serializers.ChoiceField(choices=ReportTargetTypeChoices.choices)
    target_id = serializers.UUIDField()
    reason = serializers.ChoiceField(choices=ReportReasonChoices.choices)
    description = serializers.CharField(required=False, allow_blank=True, default="")


class ContentReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentReport
        fields = [
            "id",
            "target_type",
            "reported_user",
            "reported_business",
            "reported_creator",
            "reported_post",
            "reported_event",
            "reported_plan",
            "reason",
            "description",
            "status",
            "resolution_note",
            "reviewed_at",
            "created_at",
        ]

from rest_framework import serializers

from apps.accounts.models import AccountDeletionRequest, AccountModeChoices, UserAccountMode


class UserAccountModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAccountMode
        fields = ["id", "mode", "is_active", "activated_at"]
        read_only_fields = fields


class ModeActionSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=AccountModeChoices.choices)
    switch = serializers.BooleanField(default=True, required=False)


class ModeSwitchSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=AccountModeChoices.choices)


class AccountDeletionRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountDeletionRequest
        fields = ["id", "reason", "status", "created_at", "processed_at"]
        read_only_fields = ["id", "status", "created_at", "processed_at"]

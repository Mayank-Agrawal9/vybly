from rest_framework import serializers

from apps.authentication.models import OTPPurposeChoices, OTPChannelChoices
from apps.common.validators import normalize_mobile_number


class SendOTPSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(
        choices=OTPChannelChoices.choices,
        default=OTPChannelChoices.MOBILE,
    )
    mobile_number = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    purpose = serializers.ChoiceField(
        choices=OTPPurposeChoices.choices, default=OTPPurposeChoices.AUTH,
    )

    def validate(self, attrs):
        channel = attrs["channel"]

        if channel == OTPChannelChoices.MOBILE:
            if not attrs.get("mobile_number"):
                raise serializers.ValidationError({
                    "mobile_number": "Mobile number is required."
                })

        elif channel == OTPChannelChoices.EMAIL:
            if not attrs.get("email"):
                raise serializers.ValidationError({
                    "email": "Email address is required."
                })

        return attrs


class VerifyOTPSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(
        choices=OTPChannelChoices.choices, default=OTPChannelChoices.EMAIL,
    )
    mobile_number = serializers.CharField(max_length=25, required=False,)
    email = serializers.EmailField(required=False,)
    otp = serializers.CharField(min_length=6, max_length=6,)
    purpose = serializers.ChoiceField(
        choices=OTPPurposeChoices.choices, default=OTPPurposeChoices.AUTH, required=False,
    )

    def validate_mobile_number(self, value):
        return normalize_mobile_number(value)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_otp(self, value):
        cleaned = value.strip()

        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError(
                "OTP must be a 6-digit numeric code."
            )

        return cleaned

    def validate(self, attrs):
        channel = attrs["channel"]

        if channel == OTPChannelChoices.MOBILE:
            if not attrs.get("mobile_number"):
                raise serializers.ValidationError({
                    "mobile_number": "Mobile number is required."
                })

        elif channel == OTPChannelChoices.EMAIL:
            if not attrs.get("email"):
                raise serializers.ValidationError({
                    "email": "Email address is required."
                })

        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

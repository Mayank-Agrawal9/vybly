from rest_framework import serializers

from apps.authentication.models import OTPChannelChoices, OTPPurposeChoices
from apps.common.validators import normalize_mobile_number


class SendOTPSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(
        choices=OTPChannelChoices.choices,
        default=OTPChannelChoices.MOBILE,
        required=False,
    )
    mobile_number = serializers.CharField(max_length=25, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    purpose = serializers.ChoiceField(
        choices=OTPPurposeChoices.choices,
        default=OTPPurposeChoices.AUTH,
        required=False,
    )

    def validate(self, attrs):
        if "channel" not in attrs:
            attrs["channel"] = (
                OTPChannelChoices.EMAIL
                if attrs.get("email") and not attrs.get("mobile_number")
                else OTPChannelChoices.MOBILE
            )

        channel = attrs["channel"]
        if channel == OTPChannelChoices.MOBILE:
            if not attrs.get("mobile_number"):
                raise serializers.ValidationError({"mobile_number": "Mobile number is required."})
            attrs["mobile_number"] = normalize_mobile_number(attrs["mobile_number"])
        elif channel == OTPChannelChoices.EMAIL:
            if not attrs.get("email"):
                raise serializers.ValidationError({"email": "Email address is required."})
            attrs["email"] = attrs["email"].strip().lower()
        return attrs


class VerifyOTPSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(
        choices=OTPChannelChoices.choices,
        default=OTPChannelChoices.MOBILE,
        required=False,
    )
    mobile_number = serializers.CharField(max_length=25, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    otp = serializers.CharField(min_length=6, max_length=6)
    purpose = serializers.ChoiceField(
        choices=OTPPurposeChoices.choices,
        default=OTPPurposeChoices.AUTH,
        required=False,
    )

    def validate_otp(self, value):
        cleaned = value.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError("OTP must be a 6-digit numeric code.")
        return cleaned

    def validate(self, attrs):
        if "channel" not in attrs:
            attrs["channel"] = (
                OTPChannelChoices.EMAIL
                if attrs.get("email") and not attrs.get("mobile_number")
                else OTPChannelChoices.MOBILE
            )

        channel = attrs["channel"]
        if channel == OTPChannelChoices.MOBILE:
            if not attrs.get("mobile_number"):
                raise serializers.ValidationError({"mobile_number": "Mobile number is required."})
            attrs["mobile_number"] = normalize_mobile_number(attrs["mobile_number"])
        elif channel == OTPChannelChoices.EMAIL:
            if not attrs.get("email"):
                raise serializers.ValidationError({"email": "Email address is required."})
            attrs["email"] = attrs["email"].strip().lower()
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

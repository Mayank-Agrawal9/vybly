import os
import phonenumbers
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_ATTACHMENT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".doc", ".docx", ".txt"}


def normalize_mobile_number(raw_number, default_region=None):
    """
    Parse and normalize a mobile number into strict E.164 format (e.g. +919876543210).
    Raises ValidationError if invalid.
    """
    if not raw_number or not isinstance(raw_number, str):
        raise ValidationError("Mobile number is required.")

    cleaned = raw_number.strip().replace(" ", "").replace("-", "")
    region = default_region or getattr(settings, "OTP_DEFAULT_COUNTRY_CODE", "IN")

    try:
        parsed = phonenumbers.parse(cleaned, None if cleaned.startswith("+") else region)
    except phonenumbers.NumberParseException as exc:
        raise ValidationError("Enter a valid mobile number with country code.") from exc

    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise ValidationError("Enter a valid mobile number.")

    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def validate_image_file(file_obj):
    if not file_obj:
        return
    max_mb = getattr(settings, "MAX_IMAGE_UPLOAD_SIZE_MB", 5)
    if file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Image size must not exceed {max_mb} MB.")

    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Unsupported image format. Allowed formats: jpg, jpeg, png, webp.")

    try:
        pos = file_obj.tell()
        img = Image.open(file_obj)
        img.verify()
        file_obj.seek(pos)
    except Exception as exc:
        raise ValidationError("Uploaded file is not a valid image.") from exc


def validate_attachment_file(file_obj):
    if not file_obj:
        return
    max_mb = getattr(settings, "MAX_ATTACHMENT_UPLOAD_SIZE_MB", 10)
    if file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Attachment size must not exceed {max_mb} MB.")

    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError("Unsupported attachment file type.")


def validate_http_url(url):
    if url and not url.startswith(("http://", "https://")):
        raise ValidationError("URL must begin with http:// or https://.")
    return url

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import ValidationError

from apps.common.validators import normalize_mobile_number

User = get_user_model()


class EmailOrMobileBackend(ModelBackend):
    """
    Authenticates users by normalized E.164 mobile number or email address.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (
            username
            or kwargs.get(User.USERNAME_FIELD)
            or kwargs.get("mobile_number")
            or kwargs.get("email")
        )
        if not identifier or not password:
            return None

        identifier = str(identifier).strip()
        user = None

        if "@" in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
        else:
            try:
                normalized = normalize_mobile_number(identifier)
                user = User.objects.filter(mobile_number=normalized).first()
            except ValidationError:
                user = User.objects.filter(mobile_number=identifier).first()

        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

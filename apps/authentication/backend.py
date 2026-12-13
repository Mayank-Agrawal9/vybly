from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

User = get_user_model()


class EmailOrMobileBackend(ModelBackend):

    def authenticate(
        self, request, username=None, password=None, **kwargs
    ):
        identifier = username or kwargs.get("email") or kwargs.get("mobile_number")

        if not identifier or not password:
            return None

        user = User.objects.filter(
            Q(email__iexact=identifier) | Q(mobile_number=identifier)
        ).first()

        if user and user.check_password(password):
            if self.user_can_authenticate(user):
                return user

        return None
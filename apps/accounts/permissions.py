from rest_framework import permissions


class RequireAccountMode(permissions.BasePermission):
    """
    Validates that the authenticated user's currently selected mode matches
    the required mode(s).
    """

    def __init__(self, *allowed_modes):
        self.allowed_modes = allowed_modes

    def __call__(self):
        return self

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_suspended:
            self.message = "Your account is currently suspended."
            return False
        if user.active_mode not in self.allowed_modes:
            modes_str = ", ".join(m.title() for m in self.allowed_modes)
            self.message = f"Switch account mode to {modes_str} to perform this action."
            return False
        return True

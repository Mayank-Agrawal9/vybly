from rest_framework import permissions


class IsPlaceAdminOrContributor(permissions.BasePermission):
    """
    Allows read access to published places and write access only to
    administrators or users in the 'place_contributors' group.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated or user.is_suspended:
            return False
        return bool(
            user.is_staff
            or user.groups.filter(name="place_contributors").exists()
        )

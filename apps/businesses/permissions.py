from rest_framework import permissions

from apps.accounts.models import AccountModeChoices
from apps.businesses.models import BusinessMember, BusinessMemberRoleChoices


def get_business_membership(user, business):
    if not user or not user.is_authenticated:
        return None
    return BusinessMember.objects.filter(
        business=business,
        user=user,
        is_active=True,
    ).first()


class IsBusinessMemberAndMode(permissions.BasePermission):
    """
    Allows authorized active business members (Owner, Admin, Editor) when
    the user's active_mode is set to 'business'.
    """

    allowed_roles = (
        BusinessMemberRoleChoices.OWNER,
        BusinessMemberRoleChoices.ADMIN,
        BusinessMemberRoleChoices.EDITOR,
    )

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.is_suspended:
            return False
        if user.active_mode != AccountModeChoices.BUSINESS:
            self.message = "Switch account mode to Business to perform this action."
            return False
        return True

    def has_object_permission(self, request, view, obj):
        business = getattr(obj, "business", obj)
        membership = get_business_membership(request.user, business)
        return bool(membership and membership.role in self.allowed_roles)


class IsBusinessAdminOrOwnerAndMode(IsBusinessMemberAndMode):
    allowed_roles = (
        BusinessMemberRoleChoices.OWNER,
        BusinessMemberRoleChoices.ADMIN,
    )

from rest_framework import permissions


class IsOwnerOrStaff(permissions.BasePermission):
    """Object-level guard: allow ticket creator or support staff."""

    def has_object_permission(self, request, view, obj):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or obj.creator_id == request.user.id)
        )


class IsStaffUser(permissions.BasePermission):
    """Allow access only to authenticated active support staff."""

    message = 'Only support staff can perform this action.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_staff
        )


class IsStaffForWrite(permissions.BasePermission):
    """Allow safe reads for authenticated users, but restrict updates to staff."""

    message = 'Only support staff can update tickets.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user.is_staff)

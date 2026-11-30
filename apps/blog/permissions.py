from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAuthorOrStaffForDelete(BasePermission):
    """Change: only the author. Delete: the author or staff."""

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        if request.method == "DELETE":
            return obj.author_id == request.user.id or request.user.is_staff
        return obj.author_id == request.user.id

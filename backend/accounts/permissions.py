from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Allows only logged-in users whose role is 'admin'. Checked on the server, never trusted from the client."""

    message = "Admin role required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == "admin")

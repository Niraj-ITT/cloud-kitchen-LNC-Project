from rest_framework.permissions import BasePermission

from apps.accounts.models import User


def _has_role(request, allowed_roles: set[str]) -> bool:
    user = request.user
    return bool(user and user.is_authenticated and user.role in allowed_roles)


class IsOwner(BasePermission):
    def has_permission(self, request, view):
        return _has_role(request, {User.Role.OWNER})


class IsManagerOrOwner(BasePermission):
    def has_permission(self, request, view):
        return _has_role(request, {User.Role.OWNER, User.Role.MANAGER})


class IsKitchenStaffOrManager(BasePermission):
    def has_permission(self, request, view):
        return _has_role(request, {User.Role.OWNER, User.Role.MANAGER, User.Role.KITCHEN_STAFF})


class IsDeliveryPartner(BasePermission):
    def has_permission(self, request, view):
        return _has_role(request, {User.Role.DELIVERY_PARTNER})


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return _has_role(request, {User.Role.CUSTOMER})

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts import repositories, tokens
from apps.accounts.models import User
from apps.common.errors import KitchenError, ValidationFailedError

STAFF_ROLES = {User.Role.MANAGER, User.Role.KITCHEN_STAFF, User.Role.DELIVERY_PARTNER}


class InvalidCredentialsError(KitchenError):
    code = "INVALID_CREDENTIALS"
    http_status = 401


def register_customer(email: str, password: str, name: str, phone: str = "") -> User:
    _ensure_email_available(email)
    _validate_user_password(password)
    return repositories.create_user(
        email=email,
        password=password,
        name=name,
        phone=phone,
        role=User.Role.CUSTOMER,
    )


def create_staff_user(
    email: str, password: str, name: str, role: str, phone: str = "", actor=None
) -> User:
    if role not in STAFF_ROLES:
        raise ValidationFailedError(f"Role '{role}' is not a valid staff role.")
    _ensure_email_available(email)
    _validate_user_password(password)
    user = repositories.create_user(
        email=email,
        password=password,
        name=name,
        phone=phone,
        role=role,
    )
    from apps.audit.services import record_audit

    record_audit(
        user=actor,
        action="STAFF_CREATED",
        entity=f"user:{user.id}",
        old_value=None,
        new_value={"email": user.email, "name": user.name, "role": user.role},
    )
    return user


def login_user(email: str, password: str) -> dict:
    user = repositories.find_user_by_email(email)
    if user is None or not user.check_password(password) or not user.is_active:
        raise InvalidCredentialsError("Invalid email or password.")
    return {
        "token": tokens.issue_access_token(user),
        "role": user.role,
        "name": user.name,
    }


def _ensure_email_available(email: str) -> None:
    if repositories.email_exists(email):
        raise ValidationFailedError(f"An account with email '{email}' already exists.")


def _validate_user_password(password: str) -> None:
    try:
        validate_password(password)
    except DjangoValidationError as exc:
        raise ValidationFailedError(" ".join(exc.messages)) from exc

from apps.accounts.models import User


def find_user_by_email(email: str):
    return User.objects.filter(email__iexact=email).first()


def email_exists(email: str) -> bool:
    return User.objects.filter(email__iexact=email).exists()


def create_user(email: str, password: str, name: str, phone: str, role: str) -> User:
    return User.objects.create_user(
        email=email,
        password=password,
        name=name,
        phone=phone,
        role=role,
    )

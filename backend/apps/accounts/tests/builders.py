from django.contrib.auth import get_user_model

User = get_user_model()

DEFAULT_TEST_PASSWORD = "StrongPassword!123"


def create_user(
    email: str = "customer@example.com",
    password: str = DEFAULT_TEST_PASSWORD,
    name: str = "Test Customer",
    phone: str = "9876543210",
    role: str = User.Role.CUSTOMER,
):
    return User.objects.create_user(
        email=email,
        password=password,
        name=name,
        phone=phone,
        role=role,
    )

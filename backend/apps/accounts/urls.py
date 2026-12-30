from django.urls import path

from apps.accounts.views import LoginView, MeView, RegisterView, StaffCreateView

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("me", MeView.as_view(), name="auth-me"),
    path("staff", StaffCreateView.as_view(), name="staff-create"),
]

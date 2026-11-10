"""
URL routing for accounts and authentication endpoints.
"""
from django.urls import re_path

from .user_views import SetPasswordView
from .views import (
    ChangePasswordView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    RegisterView,
)

app_name = "accounts"

urlpatterns = [
    re_path(r"^register/?$", RegisterView.as_view(), name="register"),
    re_path(r"^login/?$", LoginView.as_view(), name="login"),
    re_path(r"^refresh/?$", RefreshView.as_view(), name="refresh"),
    re_path(r"^logout/?$", LogoutView.as_view(), name="logout"),
    re_path(r"^me/?$", MeView.as_view(), name="me"),
    re_path(r"^change-password/?$", ChangePasswordView.as_view(), name="change-password"),
    re_path(r"^forgot-password/?$", ForgotPasswordView.as_view(), name="forgot-password"),
    re_path(r"^set-password/?$", SetPasswordView.as_view(), name="set-password"),
]


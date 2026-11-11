"""
URL routing for user management endpoints.
Implements PRD Section 10.4 specifications.
"""
from django.urls import re_path

from .user_views import (
    UserActivateView,
    UserApproveView,
    UserDeactivateView,
    UserDetailView,
    UserListCreateView,
    UserRejectView,
    UserResendInviteView,
    UserResetPasswordView,
)

app_name = "users"

urlpatterns = [
    re_path(r"^(?:/)?$", UserListCreateView.as_view(), name="user-list-create"),
    re_path(r"^(?:/)?(?P<pk>\d+)/?$", UserDetailView.as_view(), name="user-detail"),
    re_path(r"^(?:/)?(?P<pk>\d+)/approve/?$", UserApproveView.as_view(), name="user-approve"),
    re_path(r"^(?:/)?(?P<pk>\d+)/reject/?$", UserRejectView.as_view(), name="user-reject"),
    re_path(r"^(?:/)?(?P<pk>\d+)/deactivate/?$", UserDeactivateView.as_view(), name="user-deactivate"),
    re_path(r"^(?:/)?(?P<pk>\d+)/activate/?$", UserActivateView.as_view(), name="user-activate"),
    re_path(r"^(?:/)?(?P<pk>\d+)/resend-invite/?$", UserResendInviteView.as_view(), name="user-resend-invite"),
    re_path(r"^(?:/)?(?P<pk>\d+)/reset-password/?$", UserResetPasswordView.as_view(), name="user-reset-password"),
]


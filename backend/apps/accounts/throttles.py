"""
Rate throttling for authentication endpoints.
Follows PRD Section 12.1.
"""
from rest_framework.throttling import AnonRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    """
    Throttle login attempts per IP (5 requests / minute).
    """

    scope = "login"


class RegisterRateThrottle(AnonRateThrottle):
    """
    Throttle registration attempts per IP (5 requests / hour).
    """

    scope = "register"


class ForgotPasswordRateThrottle(AnonRateThrottle):
    """
    Throttle forgot password attempts per IP (5 requests / hour).
    Follows PRD Section 12.1.
    """

    scope = "forgot_password"


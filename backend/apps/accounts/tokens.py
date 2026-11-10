"""
Secure, one-time token generators with specific expiration timeouts.
Follows PRD Section 12.1 specifications:
- Invitation links: 3-day expiry (259,200 seconds)
- Password reset links: 1-day expiry (86,400 seconds)
Tokens are strictly single-use: setting or updating the password changes the user's
password hash, which permanently invalidates the token.
"""
from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.crypto import constant_time_compare
from django.utils.http import base36_to_int


class ExpiringTokenGenerator(PasswordResetTokenGenerator):
    """
    Base token generator allowing configurable expiration timeout per instance.
    """

    timeout_seconds = 24 * 60 * 60  # Default 1 day

    def check_token(self, user, token):
        """
        Check that a token is correct and within its configured expiration limit.
        """
        if not (user and token):
            return False

        try:
            ts_b36, _ = token.split("-")
        except ValueError:
            return False

        try:
            ts = base36_to_int(ts_b36)
        except ValueError:
            return False

        # Verify HMAC signature against active or fallback secrets
        for secret in [self.secret, *self.secret_fallbacks]:
            if constant_time_compare(
                self._make_token_with_timestamp(user, ts, secret),
                token,
            ):
                break
        else:
            return False

        # Verify token is within the timeout window
        timeout = getattr(self, "timeout_seconds", getattr(settings, "PASSWORD_RESET_TIMEOUT", 86400))
        if (self._num_seconds(self._now()) - ts) > timeout:
            return False

        return True


class InvitationTokenGenerator(ExpiringTokenGenerator):
    """
    Generates single-use invitation tokens with 3-day validity (PRD Section 12.1).
    """

    key_salt = "apps.accounts.tokens.InvitationTokenGenerator"
    timeout_seconds = getattr(settings, "INVITATION_TIMEOUT", 3 * 24 * 60 * 60)


class PasswordResetTokenGeneratorCustom(ExpiringTokenGenerator):
    """
    Generates single-use password reset tokens with 1-day validity (PRD Section 12.1).
    """

    key_salt = "apps.accounts.tokens.PasswordResetTokenGenerator"
    timeout_seconds = getattr(settings, "PASSWORD_RESET_TIMEOUT", 24 * 60 * 60)


invitation_token_generator = InvitationTokenGenerator()
password_reset_token_generator = PasswordResetTokenGeneratorCustom()


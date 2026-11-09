"""
Custom user manager for the SANDESH user model.
"""
from django.contrib.auth.base_user import BaseUserManager
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """
    Custom user model manager where email is the unique identifier
    for authentication instead of usernames.
    """

    def normalize_email(self, email: str) -> str:
        """
        Normalize the email address by lowercasing and stripping whitespace.
        """
        email = super().normalize_email(email)
        return email.lower().strip() if email else ""

    def get_by_natural_key(self, username: str):
        """
        Look up user by natural key (case-insensitive email).
        """
        normalized_email = username.lower().strip() if username else ""
        return self.get(**{self.model.USERNAME_FIELD: normalized_email})

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        """
        Create and save a standard user with the given email and password.
        New users default to PENDING status unless explicitly specified.
        """
        if not email:
            raise ValueError(_("An email address must be provided."))

        email = self.normalize_email(email)
        # Import inside method or rely on model default to avoid circular import
        from .models import UserStatus

        extra_fields.setdefault("status", UserStatus.PENDING)

        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        """
        Create and save a superuser with the given email and password.
        Superusers must have is_staff=True, is_superuser=True, status=ACTIVE, and role=ADMIN.
        """
        from .models import UserRole, UserStatus

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("status", UserStatus.ACTIVE)
        extra_fields.setdefault("role", UserRole.ADMIN)
        extra_fields.setdefault("full_name", "System Administrator")

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))
        if extra_fields.get("status") != UserStatus.ACTIVE:
            raise ValueError(_("Superuser must have status=ACTIVE."))
        if extra_fields.get("role") != UserRole.ADMIN:
            raise ValueError(_("Superuser must have role=ADMIN."))
        if not password:
            raise ValueError(_("Superuser must have a password."))

        return self.create_user(email, password=password, **extra_fields)


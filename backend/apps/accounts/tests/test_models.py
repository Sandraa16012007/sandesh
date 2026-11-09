"""
Tests for accounts application models and UserManager.
"""
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts.models import User, UserRole, UserStatus


@pytest.mark.django_db
class TestUserModel:
    def test_create_user_success(self):
        user = User.objects.create_user(
            email="TEST@Example.COM",
            full_name="Test User",
            password="SecurePassword123!",
        )
        assert user.pk is not None
        # Email stored lowercase
        assert user.email == "test@example.com"
        # Password hashed
        assert user.check_password("SecurePassword123!")
        assert not user.password.startswith("SecurePassword123!")
        # Default status is PENDING
        assert user.status == UserStatus.PENDING
        # is_active property is False for PENDING
        assert user.is_active is False
        assert user.is_staff is False
        assert user.is_superuser is False
        assert user.role is None

    def test_email_uniqueness_enforced(self):
        User.objects.create_user(
            email="duplicate@example.com",
            full_name="First User",
            password="Password123!",
        )
        with pytest.raises(IntegrityError):
            User.objects.create_user(
                email="duplicate@example.com",
                full_name="Second User",
                password="Password123!",
            )

    def test_email_uniqueness_case_insensitive_handling(self):
        User.objects.create_user(
            email="same@example.com",
            full_name="First User",
            password="Password123!",
        )
        with pytest.raises(IntegrityError):
            User.objects.create_user(
                email="SAME@EXAMPLE.COM",
                full_name="Second User",
                password="Password123!",
            )

    def test_create_user_without_email_raises_error(self):
        with pytest.raises(ValueError, match="An email address must be provided"):
            User.objects.create_user(
                email="",
                full_name="No Email",
                password="Password123!",
            )

    def test_active_user_must_have_role(self):
        user = User(
            email="active_no_role@example.com",
            full_name="Active Without Role",
            status=UserStatus.ACTIVE,
            role=None,
        )
        user.set_password("Password123!")
        with pytest.raises(ValidationError):
            user.clean()

        with pytest.raises(ValidationError):
            user.save()

    def test_is_active_property_reflects_status(self):
        user = User.objects.create_user(
            email="status_check@example.com",
            full_name="Status Check",
            password="Password123!",
            status=UserStatus.PENDING,
        )
        assert user.is_active is False

        user.status = UserStatus.INVITED
        assert user.is_active is False

        user.status = UserStatus.DEACTIVATED
        assert user.is_active is False

        user.status = UserStatus.ACTIVE
        user.role = UserRole.COMMUNICATION_TEAM
        assert user.is_active is True

    def test_is_active_setter(self):
        user = User.objects.create_user(
            email="setter_check@example.com",
            full_name="Setter Check",
            password="Password123!",
            status=UserStatus.ACTIVE,
            role=UserRole.CAMPAIGN_MANAGER,
        )
        assert user.is_active is True
        user.is_active = False
        assert user.status == UserStatus.DEACTIVATED
        assert user.is_active is False

        user.is_active = True
        assert user.status == UserStatus.ACTIVE
        assert user.is_active is True


@pytest.mark.django_db
class TestUserManager:
    def test_create_superuser_success(self):
        admin_user = User.objects.create_superuser(
            email="ADMIN@Example.COM",
            password="SuperPassword123!",
            full_name="Admin Name",
        )
        assert admin_user.pk is not None
        assert admin_user.email == "admin@example.com"
        assert admin_user.is_staff is True
        assert admin_user.is_superuser is True
        assert admin_user.status == UserStatus.ACTIVE
        assert admin_user.role == UserRole.ADMIN
        assert admin_user.is_active is True
        assert admin_user.check_password("SuperPassword123!")

    def test_create_superuser_validation_failures(self):
        with pytest.raises(ValueError, match="Superuser must have is_staff=True"):
            User.objects.create_superuser(
                email="admin1@example.com",
                password="Password123!",
                is_staff=False,
            )

        with pytest.raises(ValueError, match="Superuser must have is_superuser=True"):
            User.objects.create_superuser(
                email="admin2@example.com",
                password="Password123!",
                is_superuser=False,
            )

        with pytest.raises(ValueError, match="Superuser must have status=ACTIVE"):
            User.objects.create_superuser(
                email="admin3@example.com",
                password="Password123!",
                status=UserStatus.PENDING,
            )

        with pytest.raises(ValueError, match="Superuser must have role=ADMIN"):
            User.objects.create_superuser(
                email="admin4@example.com",
                password="Password123!",
                role=UserRole.COMMUNICATION_TEAM,
            )


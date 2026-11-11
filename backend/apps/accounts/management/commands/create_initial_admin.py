"""
Management command to bootstrap the first active Administrator.
PRD Section 8.2 D2-17.

Usage:
    python manage.py create_initial_admin
    python manage.py create_initial_admin --email admin@example.com --full-name "Admin User"

The command is idempotent: if an active Administrator already exists it exits
cleanly without creating a duplicate.  Passwords are collected via getpass and
are never echoed to the terminal or written to any log file.
"""
import getpass
import sys

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User, UserRole, UserStatus


class Command(BaseCommand):
    help = (
        "Create the first active Administrator account for SANDESH. "
        "Idempotent: aborts if an active Administrator already exists."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            type=str,
            help="Email address for the administrator account.",
        )
        parser.add_argument(
            "--full-name",
            type=str,
            dest="full_name",
            help="Full name for the administrator account.",
        )

    def handle(self, *args, **options):
        # Guard: idempotent — refuse if an active admin already exists
        if User.objects.filter(role=UserRole.ADMIN, status=UserStatus.ACTIVE).exists():
            self.stdout.write(
                self.style.WARNING(
                    "An active Administrator already exists. "
                    "No new administrator was created."
                )
            )
            return

        self.stdout.write(self.style.MIGRATE_HEADING("SANDESH — Create Initial Administrator"))
        self.stdout.write("")

        # Collect email
        email = options.get("email")
        if not email:
            try:
                email = input("Email address: ").strip().lower()
            except KeyboardInterrupt:
                self.stdout.write("")
                raise CommandError("Aborted.")

        if not email:
            raise CommandError("Email address is required.")

        # Collect full name
        full_name = options.get("full_name")
        if not full_name:
            try:
                full_name = input("Full name: ").strip()
            except KeyboardInterrupt:
                self.stdout.write("")
                raise CommandError("Aborted.")

        if not full_name:
            raise CommandError("Full name is required.")

        # Collect password (via getpass — never echoed)
        try:
            password = getpass.getpass("Password: ")
            password_confirm = getpass.getpass("Password (again): ")
        except KeyboardInterrupt:
            self.stdout.write("")
            raise CommandError("Aborted.")

        if not password:
            raise CommandError("Password is required.")

        if password != password_confirm:
            raise CommandError("Passwords do not match.")

        # Build a temporary user object for password validation without saving
        temp_user = User(email=email, full_name=full_name)
        try:
            password_validation.validate_password(password, user=temp_user)
        except ValidationError as exc:
            raise CommandError("\n".join(exc.messages))

        # Check for existing account with same email
        if User.objects.filter(email=email).exists():
            raise CommandError(
                f"A user with email '{email}' already exists. "
                "Use the admin panel or update-user command to change their role."
            )

        # Create the administrator
        try:
            user = User.objects.create_user(
                email=email,
                password=password,
                full_name=full_name,
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
                is_staff=True,
                is_superuser=False,  # Explicit: not Django superuser, uses RBAC
            )
        except Exception as exc:  # pragma: no cover
            raise CommandError(f"Failed to create administrator: {exc}")

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Administrator '{user.full_name}' <{user.email}> created successfully."
            )
        )
        self.stdout.write(
            "They can now sign in at the SANDESH login page."
        )


"""
Contact-data masking utilities and serializer mixins for SANDESH.
Implements PRD Section 6.4 (Masked contact data for Communication Team)
and Appendix A5 / Section 10.7 specifications.
"""
import re
from typing import Any, Mapping
from django.conf import settings

from apps.accounts.models import UserRole


def mask_email(email: str | None) -> str | None:
    """
    Mask an email address for privacy (e.g., 'alice@example.org' -> 'a***@example.org').
    Preserves the domain part and first character of the username.
    """
    if not email:
        return email

    email_str = str(email).strip()
    if "@" not in email_str:
        return email_str

    local, domain = email_str.split("@", 1)
    if not local:
        return f"***@{domain}"

    first_char = local[0]
    return f"{first_char}***@{domain}"


def mask_phone(phone: str | None) -> str | None:
    """
    Mask a phone number for privacy (e.g., '+919876543210' -> '+91 98******10').
    Preserves country prefix and the first 2 and last 2 digits of the national number.
    """
    if not phone:
        return phone

    phone_str = str(phone).strip()
    digits = re.sub(r"\D", "", phone_str)

    if len(digits) < 4:
        return "***"

    has_plus = phone_str.startswith("+")

    if len(digits) == 10:
        # Standard 10-digit number without country code
        prefix = "+91 " if has_plus else ""
        masked_national = f"{digits[:2]}******{digits[-2:]}"
        return f"{prefix}{masked_national}"

    if len(digits) == 12 and digits.startswith("91"):
        # 12-digit Indian number with country code 91
        prefix = "+91 "
        national = digits[2:]
        masked_national = f"{national[:2]}******{national[-2:]}"
        return f"{prefix}{masked_national}"

    # Generic phone number with length > 4
    visible_prefix = digits[:2]
    visible_suffix = digits[-2:]
    stars_count = max(len(digits) - 4, 4)
    prefix_str = "+" if has_plus else ""
    return f"{prefix_str}{visible_prefix}{'*' * stars_count}{visible_suffix}"


def should_mask_contact_data(user: Any) -> bool:
    """
    Determines whether contact-data masking applies to the current user.
    Masking applies when MASK_PII_FOR_COMM_TEAM is enabled and user is COMMUNICATION_TEAM.
    Administrators, Campaign Managers, and Superusers see unmasked contact data.
    """
    if not getattr(settings, "MASK_PII_FOR_COMM_TEAM", True):
        return False

    if not user or not getattr(user, "is_authenticated", False):
        return True

    if getattr(user, "is_superuser", False):
        return False

    return getattr(user, "role", None) == UserRole.COMMUNICATION_TEAM


def mask_contact_data(data: Mapping[str, Any], user: Any) -> dict[str, Any]:
    """
    Service-level contact data masking. Returns a copy of the dictionary
    with email and phone masked if masking rules apply for the user.
    """
    result = dict(data)
    if should_mask_contact_data(user):
        if "email" in result and result["email"] is not None:
            result["email"] = mask_email(result["email"])
        if "phone" in result and result["phone"] is not None:
            result["phone"] = mask_phone(result["phone"])
    return result


class ContactMaskingSerializerMixin:
    """
    DRF Serializer mixin that applies contact-data masking at serializer level
    for users with the COMMUNICATION_TEAM role.
    """

    maskable_fields = ("email", "phone")

    def to_representation(self, instance: Any) -> dict[str, Any]:
        ret = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None

        if should_mask_contact_data(user):
            for field in self.maskable_fields:
                if field in ret and ret[field]:
                    if "email" in field:
                        ret[field] = mask_email(ret[field])
                    elif "phone" in field:
                        ret[field] = mask_phone(ret[field])
        return ret

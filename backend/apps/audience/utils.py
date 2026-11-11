"""
Audience utilities: phone normalization (E.164, default region IN) and age
calculation from a date of birth (PRD Sections 9.5 and 10.7).
"""
from __future__ import annotations

import calendar
from datetime import date
from typing import Optional

import phonenumbers
from django.utils import timezone

DEFAULT_PHONE_REGION = "IN"
INVALID_PHONE_MESSAGE = (
    "Enter a valid phone number. Indian numbers may be entered as 10 digits "
    "or in international format (e.g. +919876543210)."
)


def normalize_phone(raw: Optional[str], default_region: str = DEFAULT_PHONE_REGION) -> Optional[str]:
    """
    Normalize a phone number to E.164.

    A bare 10-digit Indian number is parsed with the IN region. Anything that
    is not a valid, possible number raises ``ValueError`` so callers can turn
    it into a field-level validation error.
    """
    if raw is None:
        return None

    value = str(raw).strip()
    if not value:
        return None

    # Accept the international "00" access prefix.
    if value.startswith("00"):
        value = f"+{value[2:]}"

    try:
        number = phonenumbers.parse(value, default_region)
    except phonenumbers.NumberParseException as exc:  # pragma: no cover - message only
        raise ValueError(INVALID_PHONE_MESSAGE) from exc

    if not phonenumbers.is_possible_number(number) or not phonenumbers.is_valid_number(number):
        raise ValueError(INVALID_PHONE_MESSAGE)

    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def calculate_age(
    date_of_birth: Optional[date],
    today: Optional[date] = None,
) -> Optional[int]:
    """
    Derive age in whole years. Returns ``None`` when no DOB is stored and a
    negative age (future DOB) is reported as ``-1`` so callers can reject it.

    The birthday boundary is inclusive: the age increments on the birthday
    itself. A 29 February birthday increments on 1 March in non-leap years.
    """
    if date_of_birth is None:
        return None

    reference = today or timezone.localdate()
    years = reference.year - date_of_birth.year
    if (reference.month, reference.day) < (date_of_birth.month, date_of_birth.day):
        years -= 1
    return years


def shift_years(reference: date, years: int) -> date:
    """
    Shift a date by whole years, clamping 29 February to 28 February when the
    target year is not a leap year. Used to translate age filters into DOB
    ranges (PRD Section 9.5).
    """
    target_year = reference.year + years
    day = reference.day
    if reference.month == 2 and day == 29 and not calendar.isleap(target_year):
        day = 28
    return reference.replace(year=target_year, day=day)

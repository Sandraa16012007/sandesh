"""
Management command: seed_masters

Seeds canonical master data from PRD Appendix A:
  * 13 languages
  * 28 States + 8 Union Territories
  * 11 occupations

The command is idempotent: rows are matched on their natural key and updated
with the canonical values, so re-running repairs drifted or partially seeded
data instead of duplicating it.

Districts are intentionally NOT seeded here. The PRD references an
LGD-derived district dataset but does not ship it, so seeding an invented or
partial list would misrepresent coverage. Use `seed_districts` with an
LGD-derived CSV (see `docs/data/districts.md`) to load district data.
"""
from django.core.management.base import BaseCommand

from apps.masters.models import Language, Occupation, State, StateType


LANGUAGES = [
    # (code, name, native_name, script, is_rtl, sort_order)
    ("en", "English", "English", "Latin", False, 1),
    ("hi", "Hindi", "हिन्दी", "Devanagari", False, 2),
    ("bn", "Bengali", "বাংলা", "Bengali", False, 3),
    ("mr", "Marathi", "मराठी", "Devanagari", False, 4),
    ("te", "Telugu", "తెలుగు", "Telugu", False, 5),
    ("ta", "Tamil", "தமிழ்", "Tamil", False, 6),
    ("gu", "Gujarati", "ગુજરાતી", "Gujarati", False, 7),
    ("ur", "Urdu", "اردو", "Perso-Arabic", True, 8),
    ("kn", "Kannada", "ಕನ್ನಡ", "Kannada", False, 9),
    ("or", "Odia", "ଓଡ଼ିଆ", "Odia", False, 10),
    ("ml", "Malayalam", "മലയാളം", "Malayalam", False, 11),
    ("pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi", False, 12),
    ("as", "Assamese", "অসমীয়া", "Bengali-Assamese", False, 13),
]

STATES = [
    # (code, name, type) - ISO 3166-2:IN codes
    ("AP", "Andhra Pradesh", StateType.STATE),
    ("AR", "Arunachal Pradesh", StateType.STATE),
    ("AS", "Assam", StateType.STATE),
    ("BR", "Bihar", StateType.STATE),
    ("CT", "Chhattisgarh", StateType.STATE),
    ("GA", "Goa", StateType.STATE),
    ("GJ", "Gujarat", StateType.STATE),
    ("HR", "Haryana", StateType.STATE),
    ("HP", "Himachal Pradesh", StateType.STATE),
    ("JH", "Jharkhand", StateType.STATE),
    ("KA", "Karnataka", StateType.STATE),
    ("KL", "Kerala", StateType.STATE),
    ("MP", "Madhya Pradesh", StateType.STATE),
    ("MH", "Maharashtra", StateType.STATE),
    ("MN", "Manipur", StateType.STATE),
    ("ML", "Meghalaya", StateType.STATE),
    ("MZ", "Mizoram", StateType.STATE),
    ("NL", "Nagaland", StateType.STATE),
    ("OD", "Odisha", StateType.STATE),
    ("PB", "Punjab", StateType.STATE),
    ("RJ", "Rajasthan", StateType.STATE),
    ("SK", "Sikkim", StateType.STATE),
    ("TN", "Tamil Nadu", StateType.STATE),
    ("TS", "Telangana", StateType.STATE),
    ("TR", "Tripura", StateType.STATE),
    ("UP", "Uttar Pradesh", StateType.STATE),
    ("UK", "Uttarakhand", StateType.STATE),
    ("WB", "West Bengal", StateType.STATE),
    # Union Territories
    ("AN", "Andaman and Nicobar Islands", StateType.UT),
    ("CH", "Chandigarh", StateType.UT),
    ("DH", "Dadra and Nagar Haveli and Daman and Diu", StateType.UT),
    ("DL", "Delhi", StateType.UT),
    ("JK", "Jammu and Kashmir", StateType.UT),
    ("LA", "Ladakh", StateType.UT),
    ("LD", "Lakshadweep", StateType.UT),
    ("PY", "Puducherry", StateType.UT),
]

OCCUPATIONS = [
    # (name, sort_order)
    ("Student", 1),
    ("Teacher / Educator", 2),
    ("Healthcare Worker", 3),
    ("Government Employee", 4),
    ("Farmer", 5),
    ("Private Sector Employee", 6),
    ("Self-Employed / Business", 7),
    ("Homemaker", 8),
    ("Retired", 9),
    ("Unemployed", 10),
    ("Other", 11),
]


class Command(BaseCommand):
    help = (
        "Seed canonical master data: 13 languages, 36 states/UTs and 11 "
        "occupations. Idempotent."
    )

    def handle(self, *args, **options):
        self.seed_languages()
        self.seed_states()
        self.seed_occupations()

        self.stdout.write("")
        self.stdout.write(
            self.style.WARNING(
                "Districts were NOT seeded: the PRD does not include a complete "
                "LGD-derived district dataset. Load districts with:\n"
                "    python manage.py seed_districts --file <lgd-districts.csv>\n"
                "See docs/data/districts.md for the expected format."
            )
        )

    def seed_languages(self):
        created_count = 0
        for code, name, native_name, script, is_rtl, sort_order in LANGUAGES:
            _, created = Language.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "native_name": native_name,
                    "script": script,
                    "is_rtl": is_rtl,
                    "is_active": True,
                    "sort_order": sort_order,
                },
            )
            if created:
                created_count += 1
        total = Language.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Languages: {created_count} created, {total} total."
            )
        )

    def seed_states(self):
        created_count = 0
        for code, name, state_type in STATES:
            _, created = State.objects.update_or_create(
                code=code,
                defaults={"name": name, "type": state_type},
            )
            if created:
                created_count += 1
        total = State.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"States/UTs: {created_count} created, {total} total."
            )
        )

    def seed_occupations(self):
        created_count = 0
        for name, sort_order in OCCUPATIONS:
            _, created = Occupation.objects.update_or_create(
                name=name,
                defaults={"sort_order": sort_order, "is_active": True},
            )
            if created:
                created_count += 1
        total = Occupation.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Occupations: {created_count} created, {total} total."
            )
        )

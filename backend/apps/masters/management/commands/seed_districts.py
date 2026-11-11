"""
Management command: seed_districts

Imports districts from an LGD-derived CSV file. The PRD (Section 9.4 and
Appendix A) requires districts from the Local Government Directory dataset but
does not bundle that dataset, so the data is supplied by the operator.

CSV format (header row required, UTF-8, comma separated):

    state_code,name,lgd_code
    MH,Pune,490
    MH,Mumbai Suburban,491
    KL,Thiruvananthapuram,307

* `state_code` must match an existing `states.code` (ISO 3166-2:IN without the
  `IN-` prefix, e.g. `MH`). Rows for unknown states are reported and skipped;
  run `seed_masters` first.
* `name` is required. `lgd_code` is optional.
* Rows are matched on `(state, name)` and updated, so re-running is safe.

The command never invents data. It prints exactly how many rows were created,
updated and skipped so coverage is never overstated.
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.masters.models import District, State


class Command(BaseCommand):
    help = "Import districts from an LGD-derived CSV (state_code,name,lgd_code)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            required=True,
            help="Path to the LGD-derived districts CSV.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and report without writing to the database.",
        )

    def handle(self, *args, **options):
        path = Path(options["file"])
        dry_run = options["dry_run"]

        if not path.is_file():
            raise CommandError(f"File not found: {path}")

        states_by_code = {state.code.upper(): state for state in State.objects.all()}
        if not states_by_code:
            raise CommandError(
                "No states found. Run `python manage.py seed_masters` first."
            )

        created = updated = skipped = 0
        skipped_details: list[str] = []
        seen: set[tuple[int, str]] = set()

        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required_headers = {"state_code", "name"}
            if not reader.fieldnames or not required_headers.issubset(
                {header.strip() for header in reader.fieldnames if header}
            ):
                raise CommandError(
                    "CSV must contain at least the headers: state_code, name."
                )

            rows = list(reader)

        with transaction.atomic():
            for line_number, row in enumerate(rows, start=2):
                state_code = (row.get("state_code") or "").strip().upper()
                name = (row.get("name") or "").strip()
                lgd_code = (row.get("lgd_code") or "").strip() or None

                if not state_code or not name:
                    skipped += 1
                    skipped_details.append(
                        f"line {line_number}: state_code and name are required"
                    )
                    continue

                state = states_by_code.get(state_code)
                if not state:
                    skipped += 1
                    skipped_details.append(
                        f"line {line_number}: unknown state_code '{state_code}'"
                    )
                    continue

                key = (state.pk, name)
                if key in seen:
                    skipped += 1
                    skipped_details.append(
                        f"line {line_number}: duplicate district '{name}' in file"
                    )
                    continue
                seen.add(key)

                if dry_run:
                    if District.objects.filter(state=state, name=name).exists():
                        updated += 1
                    else:
                        created += 1
                    continue

                _, was_created = District.objects.update_or_create(
                    state=state,
                    name=name,
                    defaults={"lgd_code": lgd_code},
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

            if dry_run:
                transaction.set_rollback(True)

        prefix = "DRY RUN - " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}Districts: {created} created, {updated} updated, "
                f"{skipped} skipped."
            )
        )
        for detail in skipped_details[:20]:
            self.stdout.write(self.style.WARNING(f"  {detail}"))
        if len(skipped_details) > 20:
            self.stdout.write(
                self.style.WARNING(
                    f"  ... and {len(skipped_details) - 20} more skipped rows."
                )
            )

"""
CSV audience import service (PRD Sections 8.3, 9.6, 12.1 and Appendix B).

Responsibilities
----------------
* File-level validation (extension, size, UTF-8, headers, row limit).
* Independent row validation with lookup values resolved case-insensitively.
* Duplicate detection against the database and earlier rows in the same file.
* Chunked inserts (500 rows per transaction) with progress tracking.
* Row-error persistence and the formula-injection-safe error CSV report.

The uploaded CSV text is stored on the job only while processing runs and is
always cleared in a ``finally`` block, for successful and failed jobs alike.
"""
from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import PurePath
from typing import Any, Optional

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department

from .exceptions import InvalidImportFile
from .models import (
    AudienceMember,
    AudienceSource,
    Gender,
    ImportJob,
    ImportJobStatus,
    ImportRowError,
)
from .utils import calculate_age, normalize_phone

logger = logging.getLogger(__name__)

MAX_AGE = 120
DEFAULT_MAX_FILE_MB = 5
DEFAULT_MAX_ROWS = 10_000
DEFAULT_CHUNK_SIZE = 500
PROGRESS_INTERVAL = 500

# Complete Appendix B header list, in order. The template download uses this
# exact list and the error report appends the original values in this order.
CSV_HEADERS: tuple[str, ...] = (
    "full_name",
    "email",
    "phone",
    "date_of_birth",
    "gender",
    "occupation",
    "preferred_language",
    "state",
    "district",
    "city",
    "department_code",
    "designation",
    "organization_name",
    "consent_given",
    "consent_email",
    "consent_sms",
    "consent_whatsapp",
    "consent_push",
)

REQUIRED_HEADERS: tuple[str, ...] = (
    "full_name",
    "email",
    "phone",
    "preferred_language",
    "state",
)

TRUE_VALUES = {"yes", "true", "1", "y"}
FALSE_VALUES = {"no", "false", "0", "n"}

GENDER_LOOKUP = {
    "male": Gender.MALE,
    "female": Gender.FEMALE,
    "other": Gender.OTHER,
    "prefer not to say": Gender.PREFER_NOT_TO_SAY,
    "prefer_not_to_say": Gender.PREFER_NOT_TO_SAY,
}
GENDER_ACCEPTED = "Male, Female, Other, Prefer not to say"

DUPLICATE_CODES = {"duplicate_in_file", "duplicate_existing"}


# ---------------------------------------------------------------------------
# File-level validation
# ---------------------------------------------------------------------------
def _max_file_bytes() -> int:
    return int(
        getattr(settings, "IMPORT_MAX_FILE_MB", DEFAULT_MAX_FILE_MB)
    ) * 1024 * 1024


def _max_rows() -> int:
    return int(getattr(settings, "IMPORT_MAX_ROWS", DEFAULT_MAX_ROWS))


def _chunk_size() -> int:
    return max(1, int(getattr(settings, "IMPORT_CHUNK_SIZE", DEFAULT_CHUNK_SIZE)))


def _decode_csv(uploaded_file) -> str:
    raw = uploaded_file.read()
    if isinstance(raw, str):  # Defensive: Django always returns bytes.
        return raw
    try:
        # utf-8-sig transparently removes a leading UTF-8 BOM if present.
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidImportFile(
            "The file is not valid UTF-8. Save the CSV as UTF-8 and try again."
        ) from exc


def read_csv_text(text: str) -> tuple[list[str], list[dict[str, str]]]:
    """
    Parse CSV text into normalized headers and data rows.

    Fully blank lines are ignored and do not count towards the row limit. Any
    extra cells beyond the header count are preserved under ``__extra__`` so
    the row validator can report them.
    """
    if not text or not text.strip():
        raise InvalidImportFile("The uploaded file is empty.")

    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header_row = next(reader)
    except StopIteration as exc:  # pragma: no cover - guarded by text check
        raise InvalidImportFile("The uploaded file is empty.") from exc

    headers = [
        str(cell).strip().lstrip("\ufeff").lower() for cell in header_row
    ]
    headers = [header for header in headers if header]

    if not headers:
        raise InvalidImportFile("The CSV must include a header row.")

    duplicates = sorted({header for header in headers if headers.count(header) > 1})
    if duplicates:
        raise InvalidImportFile(
            "The CSV contains duplicate headers: " + ", ".join(duplicates) + "."
        )

    missing = [header for header in REQUIRED_HEADERS if header not in headers]
    if missing:
        raise InvalidImportFile(
            "Missing required headers: " + ", ".join(missing) + ".",
            {"missing_headers": missing, "required_headers": list(REQUIRED_HEADERS)},
        )

    rows: list[dict[str, str]] = []
    for values in reader:
        if not any(str(value).strip() for value in values):
            continue
        row: dict[str, str] = {}
        for index, header in enumerate(headers):
            row[header] = values[index].strip() if index < len(values) else ""
        if len(values) > len(headers):
            row["__extra__"] = ",".join(values[len(headers) :])
        rows.append(row)

    limit = _max_rows()
    if len(rows) > limit:
        raise InvalidImportFile(
            f"The file contains {len(rows):,} data rows; the maximum is {limit:,}.",
            {"row_count": len(rows), "max_rows": limit},
        )

    return headers, rows


def validate_import_file(uploaded_file) -> tuple[str, int]:
    """
    Validate an uploaded file before a job is created.

    Returns ``(text, row_count)``. Raises :class:`InvalidImportFile` with an
    HTTP 400 ``invalid_file`` envelope for every file-level failure.
    """
    name = str(getattr(uploaded_file, "name", "") or "")
    if not name or PurePath(name).suffix.lower() != ".csv":
        raise InvalidImportFile("Only .csv files are accepted.")

    size = int(getattr(uploaded_file, "size", 0) or 0)
    limit = _max_file_bytes()
    if size > limit:
        raise InvalidImportFile(
            f"The file is {size / (1024 * 1024):.1f} MB; the maximum is "
            f"{limit // (1024 * 1024)} MB.",
            {"size_bytes": size, "max_bytes": limit},
        )
    if size == 0:
        raise InvalidImportFile("The uploaded file is empty.")

    text = _decode_csv(uploaded_file)
    _, rows = read_csv_text(text)
    return text, len(rows)


def build_template_csv() -> str:
    """Return a header-only CSV using the exact Appendix B columns."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Lookup resolution
# ---------------------------------------------------------------------------
def _norm(value: Any) -> str:
    return str(value or "").strip().casefold()


@dataclass
class LookupCache:
    languages: dict[str, Language] = field(default_factory=dict)
    states: dict[str, State] = field(default_factory=dict)
    occupations: dict[str, Occupation] = field(default_factory=dict)
    departments: dict[str, Department] = field(default_factory=dict)
    districts_by_state: dict[tuple[int, str], District] = field(default_factory=dict)
    districts_by_name: dict[str, list[District]] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "LookupCache":
        cache = cls()

        for language in Language.objects.all():
            cache.languages[_norm(language.code)] = language
            cache.languages[_norm(language.name)] = language

        for state in State.objects.all():
            cache.states[_norm(state.code)] = state
            cache.states[_norm(state.name)] = state

        for occupation in Occupation.objects.filter(is_active=True):
            cache.occupations[_norm(occupation.name)] = occupation

        for department in Department.objects.filter(is_active=True):
            cache.departments[_norm(department.code)] = department
            if department.name:
                cache.departments[_norm(department.name)] = department

        for district in District.objects.select_related("state").all():
            cache.districts_by_state[(_state_key(district.state_id), _norm(district.name))] = district
            if district.lgd_code:
                cache.districts_by_state[
                    (_state_key(district.state_id), _norm(district.lgd_code))
                ] = district
            cache.districts_by_name.setdefault(_norm(district.name), []).append(district)

        return cache

    def accepted_languages(self) -> str:
        values = sorted(
            {f"{item.code} ({item.name})" for item in set(self.languages.values())}
        )
        return ", ".join(values)

    def accepted_states(self) -> str:
        values = sorted(
            {f"{item.code} ({item.name})" for item in set(self.states.values())}
        )
        return ", ".join(values)

    def accepted_occupations(self) -> str:
        values = sorted({item.name for item in set(self.occupations.values())})
        return ", ".join(values)

    def accepted_departments(self) -> str:
        values = sorted({item.code for item in set(self.departments.values())})
        return ", ".join(values)

    def accepted_districts(self, state: State) -> str:
        values = sorted(
            district.name
            for (state_id, _), district in self.districts_by_state.items()
            if state_id == _state_key(state.pk)
        )
        return ", ".join(sorted(set(values)))


def _state_key(value: Any) -> int:
    return int(value)


# ---------------------------------------------------------------------------
# Row validation
# ---------------------------------------------------------------------------
@dataclass
class RowIssue:
    field: str
    code: str
    message: str


def _row_value(row: dict[str, str], key: str) -> str:
    return str(row.get(key, "") or "").strip()


def _parse_boolean(value: str) -> Optional[bool]:
    lowered = value.strip().casefold()
    if not lowered:
        return None
    if lowered in TRUE_VALUES:
        return True
    if lowered in FALSE_VALUES:
        return False
    return None


def _raw_data(row: dict[str, str]) -> dict[str, str]:
    return {header: _row_value(row, header) for header in CSV_HEADERS}


def _validate_row(
    row: dict[str, str],
    *,
    job: ImportJob,
    lookups: LookupCache,
) -> tuple[Optional[AudienceMember], list[RowIssue]]:
    """
    Validate one row and build an unsaved member when it is valid.

    All checks run so the caller can store every field-level problem for the
    row. Invalid rows are never checked for duplicates (they are errors).
    """
    issues: list[RowIssue] = []

    if "__extra__" in row:
        issues.append(
            RowIssue(
                "row",
                "invalid_format",
                "The row has more values than the header row.",
            )
        )

    full_name = _row_value(row, "full_name")
    if not full_name:
        issues.append(RowIssue("full_name", "required", "Full name is required."))
    elif len(full_name) < 2:
        issues.append(
            RowIssue(
                "full_name",
                "invalid_value",
                "Full name must be at least 2 characters.",
            )
        )
    elif len(full_name) > 150:
        issues.append(
            RowIssue("full_name", "invalid_value", "Full name must be at most 150 characters.")
        )

    email = _row_value(row, "email").lower() or None
    if email:
        if len(email) > 254:
            issues.append(
                RowIssue("email", "invalid_value", "Email must be at most 254 characters.")
            )
            email = None
        else:
            try:
                validate_email(email)
            except DjangoValidationError:
                issues.append(
                    RowIssue("email", "invalid_format", "Enter a valid email address.")
                )
                email = None

    phone = None
    phone_raw = _row_value(row, "phone")
    if phone_raw:
        try:
            phone = normalize_phone(phone_raw)
        except ValueError as exc:
            issues.append(RowIssue("phone", "invalid_format", str(exc)))

    if not email and not phone:
        issues.append(
            RowIssue(
                "email",
                "required",
                "At least one of email or phone is required.",
            )
        )

    date_of_birth: Optional[date] = None
    dob_raw = _row_value(row, "date_of_birth")
    if dob_raw:
        try:
            date_of_birth = date.fromisoformat(dob_raw)
        except ValueError:
            issues.append(
                RowIssue(
                    "date_of_birth",
                    "invalid_format",
                    "Use an ISO date in YYYY-MM-DD format.",
                )
            )
        else:
            today = timezone.localdate()
            if date_of_birth > today:
                issues.append(
                    RowIssue(
                        "date_of_birth",
                        "invalid_value",
                        "Date of birth cannot be in the future.",
                    )
                )
                date_of_birth = None
            else:
                age = calculate_age(date_of_birth, today)
                if age is not None and age > MAX_AGE:
                    issues.append(
                        RowIssue(
                            "date_of_birth",
                            "invalid_value",
                            "Age derived from date of birth cannot exceed 120 years.",
                        )
                    )
                    date_of_birth = None

    gender_raw = _row_value(row, "gender")
    gender = ""
    if gender_raw:
        matched = GENDER_LOOKUP.get(gender_raw.casefold())
        if matched is None:
            issues.append(
                RowIssue(
                    "gender",
                    "unknown_lookup",
                    f"Unknown gender '{gender_raw}'. Accepted values: {GENDER_ACCEPTED}.",
                )
            )
        else:
            gender = matched

    language_raw = _row_value(row, "preferred_language")
    language = None
    if not language_raw:
        issues.append(
            RowIssue("preferred_language", "required", "Preferred language is required.")
        )
    else:
        language = lookups.languages.get(_norm(language_raw))
        if language is None:
            issues.append(
                RowIssue(
                    "preferred_language",
                    "unknown_lookup",
                    f"Unknown language '{language_raw}'. Accepted values: "
                    f"{lookups.accepted_languages()}.",
                )
            )

    state_raw = _row_value(row, "state")
    state = None
    if not state_raw:
        issues.append(RowIssue("state", "required", "State is required."))
    else:
        state = lookups.states.get(_norm(state_raw))
        if state is None:
            issues.append(
                RowIssue(
                    "state",
                    "unknown_lookup",
                    f"Unknown state '{state_raw}'. Accepted values: "
                    f"{lookups.accepted_states()}.",
                )
            )

    district = None
    district_raw = _row_value(row, "district")
    if district_raw and state is not None:
        district = lookups.districts_by_state.get(
            (_state_key(state.pk), _norm(district_raw))
        )
        if district is None:
            same_name = lookups.districts_by_name.get(_norm(district_raw), [])
            if same_name:
                issues.append(
                    RowIssue(
                        "district",
                        "district_state_mismatch",
                        f"District '{district_raw}' does not belong to state "
                        f"'{state.name}'.",
                    )
                )
            else:
                accepted = lookups.accepted_districts(state)
                issues.append(
                    RowIssue(
                        "district",
                        "unknown_lookup",
                        f"Unknown district '{district_raw}' for state '{state.name}'. "
                        f"Accepted values: {accepted or 'none'}.",
                    )
                )

    occupation = None
    occupation_raw = _row_value(row, "occupation")
    if occupation_raw:
        occupation = lookups.occupations.get(_norm(occupation_raw))
        if occupation is None:
            issues.append(
                RowIssue(
                    "occupation",
                    "unknown_lookup",
                    f"Unknown occupation '{occupation_raw}'. Accepted values: "
                    f"{lookups.accepted_occupations()}.",
                )
            )

    department = None
    department_raw = _row_value(row, "department_code")
    if department_raw:
        department = lookups.departments.get(_norm(department_raw))
        if department is None:
            issues.append(
                RowIssue(
                    "department_code",
                    "unknown_lookup",
                    f"Unknown department code '{department_raw}'. Accepted values: "
                    f"{lookups.accepted_departments() or 'none'}.",
                )
            )

    for field_name, limit in (
        ("city", 100),
        ("designation", 100),
        ("organization_name", 200),
    ):
        value = _row_value(row, field_name)
        if len(value) > limit:
            issues.append(
                RowIssue(
                    field_name,
                    "invalid_value",
                    f"{field_name.replace('_', ' ').title()} must be at most {limit} characters.",
                )
            )

    # Consent: blank cells inherit the form-level confirmation/source.
    consent_given = True
    consent_raw = _row_value(row, "consent_given")
    if consent_raw:
        parsed = _parse_boolean(consent_raw)
        if parsed is None:
            issues.append(
                RowIssue(
                    "consent_given",
                    "invalid_value",
                    "Use yes/no or true/false for consent_given.",
                )
            )
            consent_given = False
        else:
            consent_given = parsed

    channel_values: dict[str, bool] = {}
    for channel in ("consent_email", "consent_sms", "consent_whatsapp", "consent_push"):
        raw = _row_value(row, channel)
        if not raw:
            channel_values[channel] = consent_given
            continue
        parsed = _parse_boolean(raw)
        if parsed is None:
            issues.append(
                RowIssue(
                    channel,
                    "invalid_value",
                    f"Use yes/no or true/false for {channel}.",
                )
            )
            channel_values[channel] = False
        else:
            channel_values[channel] = parsed

    if not consent_given and any(channel_values.values()):
        issues.append(
            RowIssue(
                "consent_given",
                "consent_required",
                "Channel consent cannot be granted without overall consent.",
            )
        )

    if issues:
        return None, issues

    member = AudienceMember(
        full_name=full_name,
        email=email,
        phone=phone,
        date_of_birth=date_of_birth,
        gender=gender,
        preferred_language=language,
        state=state,
        district=district,
        city=_row_value(row, "city"),
        occupation=occupation,
        department=department,
        designation=_row_value(row, "designation"),
        organization_name=_row_value(row, "organization_name"),
        consent_given=consent_given,
        consent_email=channel_values["consent_email"],
        consent_sms=channel_values["consent_sms"],
        consent_whatsapp=channel_values["consent_whatsapp"],
        consent_push=channel_values["consent_push"],
        consent_source=(job.consent_source or "").strip() if consent_given else "",
        consent_recorded_at=timezone.now() if consent_given else None,
        source=AudienceSource.CSV_IMPORT,
        import_job=job,
        created_by=job.uploaded_by,
    )
    return member, []


# ---------------------------------------------------------------------------
# Processing
# ---------------------------------------------------------------------------
def _existing_contact_sets() -> tuple[set[str], set[str]]:
    emails = set(
        AudienceMember.objects.exclude(email__isnull=True)
        .values_list("email", flat=True)
        .iterator()
    )
    phones = set(
        AudienceMember.objects.exclude(phone__isnull=True)
        .values_list("phone", flat=True)
        .iterator()
    )
    return {value.lower() for value in emails if value}, {
        value for value in phones if value
    }


def _error(
    job: ImportJob,
    row_number: int,
    issue: RowIssue,
    raw_data: dict[str, str],
) -> ImportRowError:
    return ImportRowError(
        job=job,
        row_number=row_number,
        field=issue.field,
        error_code=issue.code,
        message=issue.message,
        raw_data=raw_data,
    )


def _flush_members(
    pending: list[tuple[int, AudienceMember, dict[str, str]]],
) -> tuple[int, list[tuple[int, AudienceMember, dict[str, str]]]]:
    """
    Insert one chunk inside a transaction.

    The bulk insert is wrapped in a savepoint. If a concurrent writer (or an
    unusual constraint) rejects the chunk, the fallback inserts row by row so
    the job still records an exact created/duplicate split. Unique indexes stop
    retries from ever creating duplicates.
    """
    if not pending:
        return 0, []

    created = 0
    duplicates: list[tuple[int, AudienceMember, dict[str, str]]] = []

    with transaction.atomic():
        try:
            with transaction.atomic():
                AudienceMember.objects.bulk_create(
                    [member for _, member, _ in pending], batch_size=len(pending)
                )
            created = len(pending)
        except IntegrityError:
            for row_number, member, raw_data in pending:
                try:
                    with transaction.atomic():
                        member.save()
                    created += 1
                except IntegrityError:
                    duplicates.append((row_number, member, raw_data))

    return created, duplicates


def _persist_progress(
    job: ImportJob,
    *,
    processed: int,
    created: int,
    duplicates: int,
    errors: int,
    row_errors: list[ImportRowError],
) -> None:
    if row_errors:
        ImportRowError.objects.bulk_create(row_errors, batch_size=500)
        row_errors.clear()
    ImportJob.objects.filter(pk=job.pk).update(
        processed_rows=processed,
        created_count=created,
        duplicate_count=duplicates,
        error_count=errors,
        updated_at=timezone.now(),
    )
    job.processed_rows = processed
    job.created_count = created
    job.duplicate_count = duplicates
    job.error_count = errors


def _duplicate_issue(field_name: str, value: str, code: str) -> RowIssue:
    label = "email address" if field_name == "email" else "phone number"
    return RowIssue(
        field_name,
        code,
        f"Duplicate {label} '{value}' "
        f"{'in this file' if code == 'duplicate_in_file' else 'already in the database'}; "
        "the first occurrence was kept.",
    )


def _duplicate_issue_for_member(member: AudienceMember) -> RowIssue:
    """Identify which unique contact constraint rejected a race-condition row."""
    if member.email and AudienceMember.objects.filter(
        email__iexact=member.email
    ).exists():
        return _duplicate_issue("email", member.email, "duplicate_existing")
    return _duplicate_issue("phone", member.phone or "", "duplicate_existing")


def process_import_job(job_id: int) -> ImportJob:
    """
    Process a queued job synchronously.

    Safe to call from Celery or directly in the documented synchronous
    fallback. A terminal job is returned untouched (idempotent). Any exception
    marks the job FAILED; chunks already committed remain and are reported in
    the job counters.
    """
    job = ImportJob.objects.select_related("uploaded_by").get(pk=job_id)
    if job.is_terminal:
        return job

    now = timezone.now()
    job.status = ImportJobStatus.PROCESSING
    job.started_at = now
    job.finished_at = None
    job.failure_message = ""
    job.processed_rows = 0
    job.created_count = 0
    job.duplicate_count = 0
    job.error_count = 0
    job.save(
        update_fields=[
            "status",
            "started_at",
            "finished_at",
            "failure_message",
            "processed_rows",
            "created_count",
            "duplicate_count",
            "error_count",
            "updated_at",
        ]
    )
    job.row_errors.all().delete()

    created = 0
    duplicates = 0
    errors = 0
    pending_errors: list[ImportRowError] = []
    pending_members: list[tuple[int, AudienceMember, dict[str, str]]] = []

    if not job.consent_confirmed or not (job.consent_source or "").strip():
        ImportJob.objects.filter(pk=job.pk).update(
            status=ImportJobStatus.FAILED,
            failure_message=(
                "The import requires consent confirmation and a consent source."
            ),
            finished_at=timezone.now(),
            file_content="",
            updated_at=timezone.now(),
        )
        job.refresh_from_db()
        return job

    try:
        _, rows = read_csv_text(job.file_content)
        job.total_rows = len(rows)
        ImportJob.objects.filter(pk=job.pk).update(total_rows=job.total_rows)

        lookups = LookupCache.load()
        db_emails, db_phones = _existing_contact_sets()
        seen_emails: set[str] = set()
        seen_phones: set[str] = set()
        chunk_size = _chunk_size()

        def record_chunk_duplicates(chunk_duplicates):
            nonlocal duplicates
            for dup_row, dup_member, dup_raw in chunk_duplicates:
                duplicates += 1
                issue = _duplicate_issue_for_member(dup_member)
                pending_errors.append(_error(job, dup_row, issue, dup_raw))

        for row_number, row in enumerate(rows, start=1):
            raw_data = _raw_data(row)
            member, issues = _validate_row(row, job=job, lookups=lookups)

            if issues:
                errors += 1
                for issue in issues:
                    pending_errors.append(
                        _error(job, row_number, issue, raw_data)
                    )
            else:
                email_key = member.email.lower() if member.email else None
                phone_key = member.phone or None

                duplicate_issue = None
                if email_key and email_key in seen_emails:
                    duplicate_issue = _duplicate_issue(
                        "email", member.email, "duplicate_in_file"
                    )
                elif phone_key and phone_key in seen_phones:
                    duplicate_issue = _duplicate_issue(
                        "phone", member.phone, "duplicate_in_file"
                    )
                elif email_key and email_key in db_emails:
                    duplicate_issue = _duplicate_issue(
                        "email", member.email, "duplicate_existing"
                    )
                elif phone_key and phone_key in db_phones:
                    duplicate_issue = _duplicate_issue(
                        "phone", member.phone, "duplicate_existing"
                    )

                if duplicate_issue is not None:
                    duplicates += 1
                    pending_errors.append(
                        _error(job, row_number, duplicate_issue, raw_data)
                    )
                else:
                    pending_members.append((row_number, member, raw_data))
                    if email_key:
                        seen_emails.add(email_key)
                    if phone_key:
                        seen_phones.add(phone_key)

                    if len(pending_members) >= chunk_size:
                        chunk_created, chunk_duplicates = _flush_members(
                            pending_members
                        )
                        created += chunk_created
                        record_chunk_duplicates(chunk_duplicates)
                        pending_members = []
                        # Persist after every committed chunk so a later crash
                        # still reports the rows that were written.
                        _persist_progress(
                            job,
                            processed=row_number,
                            created=created,
                            duplicates=duplicates,
                            errors=errors,
                            row_errors=pending_errors,
                        )

            if row_number % PROGRESS_INTERVAL == 0:
                # A chunk may still be open; flush it so progress is durable.
                if pending_members:
                    chunk_created, chunk_duplicates = _flush_members(
                        pending_members
                    )
                    created += chunk_created
                    record_chunk_duplicates(chunk_duplicates)
                    pending_members = []
                _persist_progress(
                    job,
                    processed=row_number,
                    created=created,
                    duplicates=duplicates,
                    errors=errors,
                    row_errors=pending_errors,
                )

        if pending_members:
            chunk_created, chunk_duplicates = _flush_members(pending_members)
            created += chunk_created
            record_chunk_duplicates(chunk_duplicates)

        total_rows = job.total_rows
        # Guard against reporting more processed rows than the file contains.
        processed = total_rows
        status = (
            ImportJobStatus.COMPLETED_WITH_ERRORS
            if errors > 0
            else ImportJobStatus.COMPLETED
        )

        _persist_progress(
            job,
            processed=processed,
            created=created,
            duplicates=duplicates,
            errors=errors,
            row_errors=pending_errors,
        )
        ImportJob.objects.filter(pk=job.pk).update(
            status=status,
            total_rows=total_rows,
            finished_at=timezone.now(),
            failure_message="",
            file_content="",
            updated_at=timezone.now(),
        )
        job.refresh_from_db()
        return job
    except Exception as exc:  # noqa: BLE001 - every failure must mark the job FAILED
        logger.exception("Import job %s failed during processing.", job.pk)
        failure_message = f"Import failed while processing ({type(exc).__name__})."
        ImportJob.objects.filter(pk=job.pk).update(
            status=ImportJobStatus.FAILED,
            failure_message=failure_message,
            finished_at=timezone.now(),
            file_content="",
            updated_at=timezone.now(),
        )
        job.refresh_from_db()
        return job


def enqueue_import_job(job: ImportJob) -> str:
    """
    Hand a job to Celery or run it synchronously.

    ``IMPORT_EXECUTION_MODE=sync`` explicitly disables Celery for local/test
    environments. In ``celery`` mode, a broker failure falls back to synchronous
    processing when ``IMPORT_SYNC_FALLBACK`` is true (the default).
    """
    mode = str(getattr(settings, "IMPORT_EXECUTION_MODE", "celery")).strip().lower()
    if mode != "celery":
        process_import_job(job.pk)
        return "sync"

    try:
        from .tasks import process_import_job_task

        process_import_job_task.delay(job.pk)
        return "celery"
    except Exception:  # noqa: BLE001 - broker may be unavailable in local/test
        if not getattr(settings, "IMPORT_SYNC_FALLBACK", True):
            raise
        logger.warning(
            "Celery is unavailable; running import job %s in synchronous fallback mode.",
            job.pk,
        )
        process_import_job(job.pk)
        return "sync"


# ---------------------------------------------------------------------------
# Error CSV (formula-injection safe)
# ---------------------------------------------------------------------------
def _escape_csv_cell(value: Any) -> str:
    """
    Prefix cells that could be interpreted as a formula (PRD Section 12.1).

    This also covers leading whitespace before a formula character, which some
    spreadsheet applications strip before evaluating the cell.
    """
    text = "" if value is None else str(value)
    if text and text.lstrip()[:1] in {"=", "+", "-", "@"}:
        return "'" + text
    return text


def build_error_csv(job: ImportJob) -> bytes:
    """
    Build the downloadable error report.

    Columns: ``row_number, field, error_code, message`` followed by the
    original row values in Appendix B order. The UTF-8 BOM keeps Indic
    characters readable when the file is opened in Excel.
    """
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(
        ["row_number", "field", "error_code", "message", *CSV_HEADERS]
    )

    errors = job.row_errors.all().order_by("row_number", "id")
    for error in errors.iterator():
        raw = error.raw_data or {}
        writer.writerow(
            [
                _escape_csv_cell(error.row_number),
                _escape_csv_cell(error.field),
                _escape_csv_cell(error.error_code),
                _escape_csv_cell(error.message),
                *[_escape_csv_cell(raw.get(header, "")) for header in CSV_HEADERS],
            ]
        )

    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def error_csv_filename(job: ImportJob) -> str:
    return f"sandesh-import-{job.pk}-errors.csv"


def template_filename() -> str:
    return "sandesh-audience-template.csv"

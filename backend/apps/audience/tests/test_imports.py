"""
CSV import tests (PRD Sections 8.3, 9.6, 10.7, 12.1, 15.1 and Appendix B).

Covers file-level rejections, row validation, lookups, duplicates, consent,
partial success, chunked inserts, Celery/sync execution, crash recovery,
error-CSV escaping and role permissions.
"""
from __future__ import annotations

import csv
import io
import time
from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.audience.import_service import (
    CSV_HEADERS,
    _escape_csv_cell,
    build_template_csv,
)
from apps.audience.models import (
    AudienceMember,
    ImportJob,
    ImportJobStatus,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def sync_import_mode(settings):
    """Run imports synchronously unless a test explicitly exercises Celery."""
    settings.IMPORT_EXECUTION_MODE = "sync"
    settings.IMPORT_SYNC_FALLBACK = True
    settings.IMPORT_CHUNK_SIZE = 500
    settings.IMPORT_MAX_ROWS = 10_000
    settings.IMPORT_MAX_FILE_MB = 5


@pytest.fixture(autouse=True)
def base_lookups(db, language, state, district, occupation):
    """Seed the lookup values referenced by ``valid_row`` defaults."""
    return None


@pytest.fixture
def api():
    return APIClient()


def make_csv(rows, headers=CSV_HEADERS) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=list(headers), extrasaction="ignore", restval=""
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def valid_row(index: int, **overrides) -> dict[str, str]:
    row = {
        "full_name": f"Imported Person {index}",
        "email": f"imported{index}@example.org",
        "phone": f"9{index:09d}",
        "date_of_birth": "1990-01-15",
        "gender": "Female",
        "occupation": "Teacher",
        "preferred_language": "hi",
        "state": "Maharashtra",
        "district": "Pune",
        "city": "Pune",
        "designation": "Officer",
        "organization_name": "SANDESH",
        "consent_given": "",
        "consent_email": "",
        "consent_sms": "",
        "consent_whatsapp": "",
        "consent_push": "",
    }
    row.update(overrides)
    return row


def upload(
    client,
    content: str | bytes,
    *,
    name: str = "audience.csv",
    consent_confirmed: bool = True,
    consent_source: str = "Website registration",
):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post(
        reverse("audience:audience-import-list"),
        {
            "file": SimpleUploadedFile(name, content, content_type="text/csv"),
            "consent_confirmed": consent_confirmed,
            "consent_source": consent_source,
        },
        format="multipart",
    )


# ---------------------------------------------------------------------------
# Template
# ---------------------------------------------------------------------------
class TestTemplate:
    def test_template_uses_complete_appendix_b_headers(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = api.get(reverse("audience:audience-import-template"))

        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("text/csv")
        assert "attachment" in response["Content-Disposition"]

        text = response.content.decode("utf-8")
        reader = csv.reader(io.StringIO(text))
        headers = next(reader)
        assert tuple(headers) == CSV_HEADERS
        assert len(headers) == 18
        # Header-only template (the downloaded file is safe to re-upload empty).
        assert list(reader) == []

    def test_template_requires_audience_import_permission(
        self, api, manager_user, comm_user
    ):
        for user in (manager_user, comm_user):
            api.force_authenticate(user)
            response = api.get(reverse("audience:audience-import-template"))
            assert response.status_code == status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# File-level validation
# ---------------------------------------------------------------------------
class TestFileValidation:
    def test_valid_csv_creates_records_and_clears_file(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(api, make_csv([valid_row(1), valid_row(2)]))

        assert response.status_code == status.HTTP_202_ACCEPTED, response.content
        job_data = response.json()["job"]
        assert job_data["status"] == ImportJobStatus.COMPLETED
        assert job_data["created_count"] == 2
        assert job_data["duplicate_count"] == 0
        assert job_data["error_count"] == 0
        assert job_data["total_rows"] == 2
        assert job_data["processed_rows"] == 2
        assert job_data["progress_percent"] == 100

        job = ImportJob.objects.get(pk=job_data["id"])
        assert job.file_content == ""
        assert job.finished_at is not None

        members = AudienceMember.objects.order_by("full_name")
        assert members.count() == 2
        first = members.first()
        assert first.source == "CSV_IMPORT"
        assert first.import_job_id == job.pk
        assert first.consent_given is True
        assert first.consent_email is True
        assert first.consent_sms is True
        assert first.consent_whatsapp is True
        assert first.consent_push is True
        assert first.consent_source == "Website registration"
        assert first.phone.startswith("+91")

    def test_imported_records_appear_in_audience_listing(self, api, admin_user):
        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(1), valid_row(2)]))

        response = api.get(reverse("audience:audience-list"), {"search": "Imported Person"})
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["count"] == 2
        assert {row["full_name"] for row in body["results"]} == {
            "Imported Person 1",
            "Imported Person 2",
        }

    def test_wrong_extension_rejected_without_job(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(api, make_csv([valid_row(1)]), name="audience.txt")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error"]["code"] == "invalid_file"
        assert ImportJob.objects.count() == 0

    def test_file_larger_than_five_megabytes_rejected(self, api, admin_user):
        api.force_authenticate(admin_user)
        oversized = b"full_name,email,phone,preferred_language,state\n" + (
            b"x" * (5 * 1024 * 1024 + 64)
        )
        response = upload(api, oversized)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error"]["code"] == "invalid_file"
        assert "maximum is 5 MB" in response.json()["error"]["message"]
        assert ImportJob.objects.count() == 0

    def test_invalid_utf8_rejected(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(api, b"\xff\xfe\x00\x00broken")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error"]["code"] == "invalid_file"
        assert "UTF-8" in response.json()["error"]["message"]
        assert ImportJob.objects.count() == 0

    def test_utf8_bom_is_tolerated(self, api, admin_user):
        api.force_authenticate(admin_user)
        content = make_csv([valid_row(1)]).encode("utf-8-sig")
        response = upload(api, content)

        assert response.status_code == status.HTTP_202_ACCEPTED, response.content
        assert response.json()["job"]["created_count"] == 1

    def test_missing_required_headers_rejected(self, api, admin_user):
        api.force_authenticate(admin_user)
        headers = tuple(h for h in CSV_HEADERS if h != "state")
        response = upload(api, make_csv([valid_row(1)], headers=headers))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        error = response.json()["error"]
        assert error["code"] == "invalid_file"
        assert error["details"]["missing_headers"] == ["state"]
        assert ImportJob.objects.count() == 0

    def test_more_than_ten_thousand_rows_rejected(self, api, admin_user):
        api.force_authenticate(admin_user)
        rows = [valid_row(i) for i in range(10_001)]
        response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        error = response.json()["error"]
        assert error["code"] == "invalid_file"
        assert error["details"]["max_rows"] == "10000"
        assert ImportJob.objects.count() == 0

    def test_consent_confirmation_is_mandatory(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(api, make_csv([valid_row(1)]), consent_confirmed=False)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        details = response.json()["error"]["details"]
        assert "consented" in str(details["consent_confirmed"])
        assert ImportJob.objects.count() == 0

    def test_consent_source_is_mandatory(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(api, make_csv([valid_row(1)]), consent_source="   ")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "consent_source" in response.json()["error"]["details"]
        assert ImportJob.objects.count() == 0


# ---------------------------------------------------------------------------
# Row-level validation
# ---------------------------------------------------------------------------
class TestRowValidation:
    def test_row_without_email_and_phone_is_invalid(self, api, admin_user):
        api.force_authenticate(admin_user)
        response = upload(
            api,
            make_csv([valid_row(1, email="", phone="")]),
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.status == ImportJobStatus.COMPLETED_WITH_ERRORS
        assert (job.created_count, job.duplicate_count, job.error_count) == (0, 0, 1)
        error = job.row_errors.get()
        assert error.row_number == 1
        assert error.field == "email"
        assert error.error_code == "required"

    def test_invalid_date_phone_and_lookups_are_reported(
        self,
        api,
        admin_user,
        language,
        state,
        district,
        other_district,
        occupation,
        department,
    ):
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1, date_of_birth="15-01-1990"),
            valid_row(2, phone="12345"),
            valid_row(3, preferred_language="Klingon"),
            valid_row(4, state="Atlantis"),
            valid_row(5, district="Bengaluru"),
            valid_row(6, gender="Robot"),
            valid_row(7, occupation="Astronaut"),
            valid_row(8, department_code="NOPE"),
        ]
        response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.error_count == 8
        assert job.created_count == 0
        by_row = {error.row_number: error for error in job.row_errors.all()}
        assert by_row[1].error_code == "invalid_format"
        assert by_row[2].error_code == "invalid_format"
        assert by_row[3].error_code == "unknown_lookup"
        assert "Accepted values" in by_row[3].message
        assert by_row[4].error_code == "unknown_lookup"
        assert by_row[5].error_code == "district_state_mismatch"
        assert by_row[6].error_code == "unknown_lookup"
        assert by_row[7].error_code == "unknown_lookup"
        assert by_row[8].error_code == "unknown_lookup"

    def test_lookup_values_match_case_insensitively(
        self, api, admin_user, occupation, department
    ):
        api.force_authenticate(admin_user)
        row = valid_row(
            1,
            preferred_language="HINDI",
            state="maharashtra",
            district="PUNE",
            occupation="teacher",
            department_code="comm",
        )
        response = upload(api, make_csv([row]))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.created_count == 1
        member = AudienceMember.objects.get()
        assert member.preferred_language.code == "hi"
        assert member.state.code == "MH"
        assert member.district.name == "Pune"
        assert member.occupation.name == "Teacher"
        assert member.department.code == "COMM"

    def test_consent_columns_override_form_confirmation(self, api, admin_user):
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1, consent_given="no"),
            valid_row(
                2,
                consent_given="no",
                consent_email="yes",
            ),
        ]
        response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.created_count == 1
        assert job.error_count == 1
        member = AudienceMember.objects.get(email="imported1@example.org")
        assert member.consent_given is False
        assert member.consent_email is False
        assert member.consent_source == ""
        error = job.row_errors.get()
        assert error.error_code == "consent_required"


# ---------------------------------------------------------------------------
# Duplicates
# ---------------------------------------------------------------------------
class TestDuplicates:
    def test_duplicate_against_database_by_email_and_phone(
        self, api, admin_user, language, state
    ):
        AudienceMember.objects.create(
            full_name="Existing Person",
            email="existing@example.org",
            phone="+919000000001",
            preferred_language=language,
            state=state,
        )
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1, email="EXISTING@example.org", phone="9000000099"),
            valid_row(2, email="new@example.org", phone="9000000001"),
        ]
        response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.created_count == 0
        assert job.duplicate_count == 2
        assert job.error_count == 0
        codes = set(job.row_errors.values_list("error_code", flat=True))
        assert codes == {"duplicate_existing"}

    def test_duplicate_within_file_first_occurrence_wins(self, api, admin_user):
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1, email="same@example.org", phone="9000000001"),
            valid_row(2, email="SAME@example.org", phone="9000000002"),
            valid_row(3, email="other@example.org", phone="9000000001"),
        ]
        response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.created_count == 1
        assert job.duplicate_count == 2
        assert job.error_count == 0
        assert AudienceMember.objects.count() == 1
        assert AudienceMember.objects.get().email == "same@example.org"
        assert set(job.row_errors.values_list("error_code", flat=True)) == {
            "duplicate_in_file"
        }

    def test_reupload_same_file_creates_no_new_records(self, api, admin_user):
        api.force_authenticate(admin_user)
        content = make_csv([valid_row(1), valid_row(2)])

        first = upload(api, content)
        assert first.status_code == status.HTTP_202_ACCEPTED
        assert first.json()["job"]["created_count"] == 2

        second = upload(api, content)
        assert second.status_code == status.HTTP_202_ACCEPTED
        job = second.json()["job"]
        assert job["created_count"] == 0
        assert job["duplicate_count"] == 2
        assert AudienceMember.objects.count() == 2

    def test_counts_add_up_for_partial_success(self, api, admin_user):
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1),
            valid_row(2),
            valid_row(3, email="", phone=""),
        ]
        upload(api, make_csv(rows))

        job = ImportJob.objects.get()
        assert job.total_rows == 3
        assert job.created_count + job.duplicate_count + job.error_count == 3
        assert job.status == ImportJobStatus.COMPLETED_WITH_ERRORS


# ---------------------------------------------------------------------------
# Chunking, execution modes and failures
# ---------------------------------------------------------------------------
class TestExecution:
    def test_rows_are_inserted_in_chunks_of_500(self, api, admin_user, settings):
        api.force_authenticate(admin_user)
        rows = [valid_row(i) for i in range(501)]
        real_bulk_create = AudienceMember.objects.bulk_create
        sizes: list[int] = []

        def record(objs, *args, **kwargs):
            sizes.append(len(objs))
            return real_bulk_create(objs, *args, **kwargs)

        with patch.object(AudienceMember.objects, "bulk_create", side_effect=record):
            response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert sizes == [500, 1]
        assert ImportJob.objects.get().created_count == 501

    def test_celery_mode_enqueues_task(self, api, admin_user, settings):
        settings.IMPORT_EXECUTION_MODE = "celery"
        api.force_authenticate(admin_user)

        with patch(
            "apps.audience.tasks.process_import_job_task.delay"
        ) as delay:
            response = upload(api, make_csv([valid_row(1)]))

        assert response.status_code == status.HTTP_202_ACCEPTED
        delay.assert_called_once()
        job = ImportJob.objects.get()
        assert job.status == ImportJobStatus.QUEUED
        assert job.created_count == 0

    def test_synchronous_fallback_when_celery_is_unavailable(
        self, api, admin_user, settings
    ):
        settings.IMPORT_EXECUTION_MODE = "celery"
        api.force_authenticate(admin_user)

        with patch(
            "apps.audience.tasks.process_import_job_task.delay",
            side_effect=RuntimeError("broker down"),
        ) as delay:
            response = upload(api, make_csv([valid_row(1)]))

        assert response.status_code == status.HTTP_202_ACCEPTED
        delay.assert_called_once()
        job = ImportJob.objects.get()
        assert job.status == ImportJobStatus.COMPLETED
        assert job.created_count == 1

    def test_crash_marks_failed_and_keeps_committed_chunks(
        self, api, admin_user, settings
    ):
        settings.IMPORT_CHUNK_SIZE = 2
        api.force_authenticate(admin_user)
        rows = [valid_row(i) for i in range(4)]
        real_bulk_create = AudienceMember.objects.bulk_create
        calls = {"count": 0}

        def flaky(objs, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("simulated crash")
            return real_bulk_create(objs, *args, **kwargs)

        with patch.object(AudienceMember.objects, "bulk_create", side_effect=flaky):
            response = upload(api, make_csv(rows))

        assert response.status_code == status.HTTP_202_ACCEPTED
        job = ImportJob.objects.get()
        assert job.status == ImportJobStatus.FAILED
        assert job.failure_message
        assert job.created_count == 2
        assert AudienceMember.objects.count() == 2
        assert job.file_content == ""
        assert job.finished_at is not None

    def test_file_content_is_cleared_even_when_processing_fails(
        self, api, admin_user, settings
    ):
        settings.IMPORT_CHUNK_SIZE = 1
        api.force_authenticate(admin_user)

        with patch.object(
            AudienceMember.objects,
            "bulk_create",
            side_effect=RuntimeError("boom"),
        ):
            upload(api, make_csv([valid_row(1)]))

        job = ImportJob.objects.get()
        assert job.status == ImportJobStatus.FAILED
        assert job.file_content == ""

    def test_directory_missing_consent_still_marks_job_failed(self, admin_user):
        from apps.audience.import_service import process_import_job

        job = ImportJob.objects.create(
            file_name="x.csv",
            file_content=build_template_csv(),
            consent_confirmed=False,
            consent_source="",
            uploaded_by=admin_user,
        )
        process_import_job(job.pk)
        job.refresh_from_db()
        assert job.status == ImportJobStatus.FAILED
        assert job.file_content == ""


# ---------------------------------------------------------------------------
# Error report
# ---------------------------------------------------------------------------
class TestErrorCsv:
    @pytest.mark.parametrize("value", ["=SUM(1,1)", "+91", "-2", "@cmd", "  =x"])
    def test_formula_cells_are_escaped(self, value):
        assert _escape_csv_cell(value).startswith("'")

    def test_plain_cells_are_not_escaped(self):
        assert _escape_csv_cell("Asha Verma") == "Asha Verma"
        assert _escape_csv_cell(10) == "10"

    def test_error_csv_preserves_indic_and_escapes_formulas(self, api, admin_user):
        api.force_authenticate(admin_user)
        rows = [
            valid_row(1, full_name="=HYPERLINK(\"http://evil\")", email="", phone=""),
            valid_row(2, full_name="आशा वर्मा", phone="12345"),
        ]
        upload(api, make_csv(rows))
        job = ImportJob.objects.get()

        response = api.get(
            reverse("audience:audience-import-errors-csv", args=[job.pk])
        )
        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("text/csv")
        text = response.content.decode("utf-8-sig")

        # Indic characters survive the round trip.
        assert "आशा वर्मा" in text
        reader = csv.reader(io.StringIO(text))
        header = next(reader)
        assert header[:4] == ["row_number", "field", "error_code", "message"]
        assert header[4:] == list(CSV_HEADERS)

        original_values = [row[4] for row in reader]
        assert "'=HYPERLINK(\"http://evil\")" in original_values

    def test_error_csv_requires_import_permission(self, api, admin_user, comm_user):
        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(1)]))
        job = ImportJob.objects.get()

        api.force_authenticate(comm_user)
        response = api.get(
            reverse("audience:audience-import-errors-csv", args=[job.pk])
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# History, detail, permissions and progress
# ---------------------------------------------------------------------------
class TestHistoryAndPermissions:
    def test_history_and_detail_expose_counts_without_raw_data(
        self, api, admin_user, comm_user
    ):
        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(1), valid_row(2, email="", phone="")]))
        job = ImportJob.objects.get()

        api.force_authenticate(comm_user)
        history = api.get(reverse("audience:audience-import-list"))
        assert history.status_code == status.HTTP_200_OK
        body = history.json()
        assert body["count"] == 1
        assert body["results"][0]["total_rows"] == 2

        detail = api.get(
            reverse("audience:audience-import-detail", args=[job.pk])
        )
        assert detail.status_code == status.HTTP_200_OK
        assert detail.json()["error_count"] == 1
        assert "raw_data" not in detail.json()

        errors = api.get(
            reverse("audience:audience-import-errors", args=[job.pk])
        )
        assert errors.status_code == status.HTTP_403_FORBIDDEN

    def test_communication_team_cannot_import_or_see_unmasked_contacts(
        self, api, admin_user, comm_user
    ):
        api.force_authenticate(comm_user)
        response = upload(api, make_csv([valid_row(1)]))
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert ImportJob.objects.count() == 0

        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(1), valid_row(2)]))
        job = ImportJob.objects.get()

        api.force_authenticate(comm_user)
        listing = api.get(reverse("audience:audience-list"))
        assert listing.status_code == status.HTTP_200_OK
        for member in listing.json()["results"]:
            assert member["email"] is None or "*" in member["email"]
            assert member["phone"] is None or "*" in member["phone"]

        assert (
            api.get(
                reverse("audience:audience-import-errors-csv", args=[job.pk])
            ).status_code
            == status.HTTP_403_FORBIDDEN
        )

    def test_manager_cannot_import(self, api, manager_user):
        api.force_authenticate(manager_user)
        response = upload(api, make_csv([valid_row(1)]))
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_progress_is_tracked_on_job(self, api, admin_user):
        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(i) for i in range(3)]))
        job = ImportJob.objects.get()
        assert job.processed_rows == 3
        assert job.total_rows == 3
        assert job.progress_percent == 100
        assert job.started_at is not None
        assert job.finished_at is not None

    def test_history_pagination_and_status_filter(self, api, admin_user):
        api.force_authenticate(admin_user)
        upload(api, make_csv([valid_row(1)]))
        upload(api, make_csv([valid_row(2)]))

        response = api.get(
            reverse("audience:audience-import-list"),
            {"status": ImportJobStatus.COMPLETED, "page_size": 10},
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["count"] == 2

        bad = api.get(
            reverse("audience:audience-import-list"), {"status": "NOPE"}
        )
        assert bad.status_code == status.HTTP_400_BAD_REQUEST


# ---------------------------------------------------------------------------
# Mandatory acceptance: 10,000 rows with seeded errors
# ---------------------------------------------------------------------------
class TestAcceptanceTenThousand:
    def test_ten_thousand_rows_with_seeded_errors(self, api, admin_user, settings):
        settings.IMPORT_CHUNK_SIZE = 500
        api.force_authenticate(admin_user)

        valid_total = 9_700
        duplicate_total = 100
        error_total = 200

        rows = []
        for index in range(valid_total):
            rows.append(valid_row(index))
        # Duplicate the email of the first 100 imported rows.
        for index in range(duplicate_total):
            rows.append(
                valid_row(
                    index,
                    full_name=f"Duplicate Person {index}",
                    phone=f"8{index:09d}",
                )
            )
        # Rows missing both contact methods.
        for index in range(error_total // 2):
            rows.append(
                valid_row(
                    20_000 + index,
                    full_name=f"Missing Contact {index}",
                    email="",
                    phone="",
                )
            )
        # Rows with an invalid phone number.
        for index in range(error_total // 2):
            rows.append(
                valid_row(
                    30_000 + index,
                    full_name=f"Bad Phone {index}",
                    email=f"badphone{index}@example.org",
                    phone="12345",
                )
            )

        assert len(rows) == 10_000
        content = make_csv(rows)

        started = time.monotonic()
        response = upload(api, content)
        elapsed = time.monotonic() - started

        assert response.status_code == status.HTTP_202_ACCEPTED, response.content
        job = ImportJob.objects.get()
        assert job.total_rows == 10_000
        assert job.created_count == valid_total
        assert job.duplicate_count == duplicate_total
        assert job.error_count == error_total
        assert (
            job.created_count + job.duplicate_count + job.error_count
            == job.total_rows
        )
        assert job.status == ImportJobStatus.COMPLETED_WITH_ERRORS
        assert AudienceMember.objects.count() == valid_total
        assert job.file_content == ""

        print(f"\n10,000-row import completed in {elapsed:.2f}s")
        assert elapsed < 60, f"10,000-row import took {elapsed:.1f}s"

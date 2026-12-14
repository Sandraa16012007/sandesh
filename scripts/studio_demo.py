"""Run the Studio or Milestone 3 demo in an isolated mock-provider Compose project."""
import argparse
import json
import os
import secrets
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LANGUAGES = ("hi", "ml", "bn", "mr")
AUTHOR = "author@example.test"
MANAGER = "manager@example.test"
ADMIN = "admin@example.test"


def expect(condition, description):
    if not condition:
        raise RuntimeError(description)


class Api:
    def __init__(self, base_url, service_token=None):
        self.base_url = base_url
        self.headers = {"X-Service-Token": service_token} if service_token else {}

    def __call__(self, method, path, data=None, *, status=200, key=None):
        headers = {"Content-Type": "application/json", **self.headers}
        if key:
            headers["Idempotency-Key"] = key
        request = Request(self.base_url + path, data=json.dumps(data).encode() if data is not None else None,
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=75) as response:
                actual, body = response.status, response.read()
        except HTTPError as error:
            with error:
                actual, body = error.code, error.read()
        payload = json.loads(body) if body else None
        if actual != status:
            problem = payload.get("error", {}) if isinstance(payload, dict) else {}
            raise RuntimeError(f"{method} {path} expected HTTP {status}, got {actual} ({problem.get('code', 'unknown')})")
        return payload

    def login(self, email, password):
        result = self("POST", "/auth/login", {"email": email, "password": password})
        self.headers["Authorization"] = "Bearer " + result["access"]


def wait_for(fetch, ready, description, *, seconds=100):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = fetch()
        if ready(result):
            return result
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}")


def content_url(campaign_id, version):
    return f"/campaigns/{campaign_id}/generated-content/{version['id']}"


def check_quality(author, path, expected=None):
    row = author("POST", f"{path}/quality-check", {}, status=201)
    expect(row["status"] == "CHECKED" and row["report"]["findings"], "quality findings are missing")
    if expected:
        expect(row["report"]["status"] == expected, f"expected {expected} quality status")
    return row, f"{path}/reviews/{row['id']}"


def approve_copy(author, manager, path):
    row, review = check_quality(author, path)
    expect(row["report"]["status"] in {"PASS", "WARNING"}, "quality findings block the demo copy")
    author("POST", review + "/submit", {"comment": "Check the confirmed library hours."})
    author("POST", review + "/approve", {}, status=403)
    decision = manager("POST", review + "/approve", {"comment": "Confirmed the notice wording."})
    expect(decision["status"] == "APPROVED" and decision["reviewed_at"], "content approval was not saved")
    return review


def draft_campaign(author, segment_id):
    start = datetime.now(timezone.utc) + timedelta(days=7)
    return author("POST", "/campaigns", {
        "title": "Community library hours", "category": "ORGANIZATIONAL_ANNOUNCEMENT", "segment": segment_id,
        "description": "Synthetic integration fixture for Saturday library hours.",
        "objectives": "Tell residents that the community library opens at ten on Saturday.",
        "start_at": start.isoformat(), "end_at": (start + timedelta(days=1)).isoformat(),
    }, status=201)


def verify_workflow(api_url, ai_url, service_token, password):
    ai = Api(ai_url, service_token)
    expect(ai("GET", "/health")["provider"] == "mock", "AI service is not running with mock generation")
    expect(ai("GET", "/v1/translation-profile")["provider"] == "mock", "AI service is not running with mock translation")
    Api(ai_url)("POST", "/v1/quality-check", {}, status=401)

    author, manager, admin = (Api(api_url) for _ in range(3))
    author("GET", "/campaigns", status=401)
    author.login(AUTHOR, password)
    manager.login(MANAGER, password)
    admin.login(ADMIN, password)
    expect("campaigns.manage" not in author("GET", "/auth/me")["permissions"], "author has manager privileges")
    segment = manager("POST", "/segments", {"name": "Library audience", "rules": {"version": 1, "filters": {}}}, status=201)
    campaign = draft_campaign(author, segment["id"])
    campaign_id = campaign["id"]
    campaign_path = f"/campaigns/{campaign_id}"

    generated = author("POST", campaign_path + "/generate", {"channels": ["EMAIL", "WHATSAPP"]}, key="demo-generation")
    replay = author("POST", campaign_path + "/generate", {"channels": ["EMAIL", "WHATSAPP"]}, key="demo-generation")
    expect(generated["id"] == replay["id"] and generated["provider"] == "mock", "generation replay or provider invalid")
    new = author("POST", content_url(campaign_id, generated) + "/regenerate", {}, status=201, key="demo-regeneration")
    expect(new["parent_id"] == generated["id"] and new["version"] == 2, "regeneration did not create a successor")
    print("PASS generation, regeneration and idempotency", flush=True)

    blocked = author("PATCH", content_url(campaign_id, new), {
        "content": "This notice is pending. Use identity number 2468 1357 9876.",
    }, status=201)
    report, blocked_review = check_quality(author, content_url(campaign_id, blocked), "BLOCKED")
    expect(any(item["code"] == "POSSIBLE_IDENTITY_DATA" for item in report["report"]["findings"]), "privacy finding missing")
    expect(author("POST", blocked_review + "/submit", {}, status=409)["error"]["code"] == "quality_blocked",
           "blocked content was accepted")
    draft = author("PATCH", content_url(campaign_id, blocked), {
        "campaign_title": "Library opening hours", "subject": "Community library opening hours",
        "content": "Please utilize the community library on Saturday. Doors open at ten.",
    }, status=201)
    row, rejected = check_quality(author, content_url(campaign_id, draft))
    expect(row["report"]["status"] != "BLOCKED", "clean revision was blocked")
    author("POST", rejected + "/submit", {})
    changes = manager("POST", rejected + "/reject", {"comment": "Specify the morning opening time."})
    expect(changes["status"] == "CHANGES_REQUESTED", "request changes did not persist")
    draft = author("PATCH", content_url(campaign_id, draft), {
        "content": "Please utilize the community library on Saturday. Doors open at ten in the morning.",
    }, status=201)
    source = content_url(campaign_id, draft)
    expect(blocked["id"] != draft["id"] and author("GET", content_url(campaign_id, blocked) + "/reviews")["results"][0]["stale"],
           "superseded quality result is still current")
    print("PASS quality blockers, stale reports and request changes", flush=True)

    identity = ai("POST", "/v1/translate", {
        "source_language": "en", "target_languages": ["en", *LANGUAGES],
        "texts": {"content": "Library notice for {{recipient_name}}."},
    })
    expect({row["language"] for row in identity["results"] if row["status"] == "ok"} == {"en", *LANGUAGES},
           "all five FastAPI language results were not returned")
    expect(identity["results"][0]["provider"] == "identity", "English identity result missing")
    job = author("POST", source + "/translations", {"target_languages": list(LANGUAGES)}, status=202)
    finished = wait_for(lambda: author("GET", source + f"/translations/jobs/{job['id']}")["job"],
                        lambda current: current["status"] in {"completed", "failed"}, "Celery translation")
    translated = {item["language"]: item["translation_id"] for item in finished["results"] if item["status"] == "ok"}
    expect(set(translated) == set(LANGUAGES), "Celery did not save all four Indic translations")
    print("PASS five FastAPI language paths and four persisted Indic translations", flush=True)

    variants = author("POST", source + "/personalizations", {"segment_ids": [segment["id"]]}, status=201)["results"]
    expect(variants[0]["segment_id"] == segment["id"] and variants[0]["status"] == "PERSONALIZED", "variation missing")
    analysis = author("POST", source + "/sentiment", {})
    expect(analysis["language"] == "en" and analysis["tone"]["clarity"], "sentiment or tone missing")
    expect(author("POST", source + "/sentiment", {})["cached"], "saved analysis was not reused")
    optimization = author("POST", source + "/optimizations", {"method": "local"}, status=201, key="demo-optimization")
    expect(optimization["comparison"]["changed_fields"], "local optimization did not save a comparison")
    author("POST", source + "/optimizations", {"method": "gemini"}, status=503)
    print("PASS audience personalization, sentiment cache and local optimization", flush=True)

    english_review = approve_copy(author, manager, source)
    english = manager("POST", english_review + "/template", {"name": "Reviewed library notice EN"}, status=201)
    expect(english["language"] == "en" and english["is_default"], "first reviewed language was not made default")
    manager("POST", english_review + "/template", {"name": "Conflicting English template"}, status=409)

    for language, translation_id in translated.items():
        translation_path = source + f"/translations/{translation_id}"
        copy = author("GET", translation_path)
        expect(copy["language"] == language and copy["provider"] == "mock", "translation language or provider invalid")
        review = approve_copy(author, manager, content_url(campaign_id, copy))
        denied = manager("POST", review + "/template", {"name": "Unaccepted translation"}, status=409)
        expect(denied["error"]["code"] == "translation_review_required", "unaccepted translation bypassed publishing")
        author("PATCH", translation_path, {"review_status": "approved"}, status=403)
        accepted = manager("PATCH", translation_path, {"review_status": "approved", "review_notes": "Mock workflow fixture."})
        expect(accepted["review_status"] == "approved" and accepted["reviewed_at"], "translation review was not saved")
        template = {"name": f"Reviewed library notice {language.upper()}"}
        if language == "hi":
            existing = manager("POST", "/templates", {
                **template, "language": language, "category": campaign["category"], "channel_hint": "ANY",
                "subject": copy["subject"], "content": copy["content"],
            }, status=201)
            matches = manager("GET", review + "/template?channel_hint=ANY")["results"]
            expect(existing["id"] in [item["id"] for item in matches], "matching template is absent")
            template = {"template_id": existing["id"]}
        linked = manager("POST", review + "/template", template, status=201)
        expect(linked["language"] == language, "linked template changed language")

    events = author("GET", source + "/review-audit")["results"]
    expect({event["action"] for event in events} >= {
        "content.quality_check", "content.review_submit", "content.review_approve", "content.review_template_link",
    }, "campaign-scoped audit events are incomplete")
    author("GET", "/audit-logs", status=403)
    admin("GET", "/audit-logs")
    print("PASS translation acceptance, human review, template creation/linking and audit history", flush=True)

    ready = manager("GET", campaign_path)
    expect(ready["status"] == "DRAFT" and len(ready["linked_templates"]) == 5, "content approval changed campaign status")
    manager("POST", campaign_path + "/approve", {}, status=409)
    author("POST", campaign_path + "/submit", {})
    author("POST", campaign_path + "/approve", {}, status=403)
    approved = manager("POST", campaign_path + "/approve", {})
    expect(approved["status"] == "APPROVED" and approved["template_snapshot_status"] == "captured", "approval snapshots missing")
    frozen = next(item for item in approved["linked_templates"] if item["template_id"] == english["template_id"])
    manager("PATCH", f"/templates/{english['template_id']}", {"content": "Edited after approval."})
    preview = manager("POST", campaign_path + "/preview", {"template_id": english["template_id"]})
    expect(preview["is_snapshot"] and preview["content"] == frozen["content_snapshot"], "approved preview changed after template edit")
    print(f"PASS campaign approval, five template snapshots and frozen preview for campaign #{campaign_id}", flush=True)


def verify_milestone_3(api_url, password):
    author, manager = Api(api_url), Api(api_url)
    author.login(AUTHOR, password)
    manager.login(MANAGER, password)
    states = manager("GET", "/meta/states")
    delhi = next(state["id"] for state in states if state["code"] == "DL")
    recipients = (
        ("english", "en", "0101", True),
        ("hindi", "hi", "0102", True),
        ("fallback", "ta", "0103", True),
        ("opted-out", "en", "0104", True),
        ("missing-phone", "en", None, True),
        ("no-sms-consent", "en", "0106", False),
    )
    member_ids = {}
    for label, language, phone_suffix, consent_sms in recipients:
        member = manager("POST", "/audience", {
            "full_name": f"M3 Demo {label}", "email": f"m3-{label}@example.test",
            "phone": f"+1202555{phone_suffix}" if phone_suffix else None,
            "state": delhi, "preferred_language": language, "consent_given": True,
            "consent_email": True, "consent_sms": consent_sms,
            "consent_source": "Synthetic Milestone 3 demo",
        }, status=201)
        member_ids[label] = member["id"]
    opted_out = manager("POST", f"/audience/{member_ids['opted-out']}/opt-out")
    expect(opted_out["is_unsubscribed"], "global opt-out was not saved")

    rules = {"version": 1, "filters": {"state_ids": [delhi], "languages": ["en", "hi", "ta"]}}
    preview = manager("POST", "/segments/preview", {"rules": rules})
    expect(preview["count"] == 5 and preview["reach_by_channel"] == {"email": 5, "sms": 4, "whatsapp": 0},
           "unexpected segment count or channel consent counts")
    segment = manager("POST", "/segments", {"name": "M3 library audience", "rules": rules}, status=201)
    members = manager("GET", f"/segments/{segment['id']}/members")["results"]
    expect({member["id"] for member in members} == {pk for label, pk in member_ids.items() if label != "opted-out"},
           "unexpected segment membership")
    print("PASS six synthetic recipients, five segment members, consent reach email=5 SMS=4", flush=True)

    campaign = draft_campaign(author, segment["id"])
    campaign_path = f"/campaigns/{campaign['id']}"
    generated = author("POST", campaign_path + "/generate", {"channels": ["SMS"]})
    draft = author("PATCH", content_url(campaign["id"], generated), {
        "subject": "Library hours", "content": "Library opens at 10 AM Saturday.", "variants": [],
    }, status=201)
    source = content_url(campaign["id"], draft)
    job = author("POST", source + "/translations", {"target_languages": ["hi"]}, status=202)
    finished = wait_for(lambda: author("GET", source + f"/translations/jobs/{job['id']}")["job"],
                        lambda current: current["status"] in {"completed", "failed"}, "Hindi translation")
    result = next((row for row in finished["results"] if row["language"] == "hi" and row["status"] == "ok"), None)
    expect(result is not None, "Hindi translation did not complete")
    translation = author("POST", source + f"/translations/{result['translation_id']}/revisions", {
        "subject": "पुस्तकालय का समय",
        "content": "शनिवार को सुबह 10 बजे पुस्तकालय खुलेगा।",
    }, status=201)
    accepted = manager("PATCH", source + f"/translations/{translation['id']}", {
        "review_status": "approved", "review_notes": "Confirmed the Hindi library hours notice.",
    })
    expect(accepted["review_status"] == "approved", "translation acceptance was not saved")

    for copy, language in [(draft, "en"), (translation, "hi")]:
        review = approve_copy(author, manager, content_url(campaign["id"], copy))
        linked = manager("POST", review + "/template", {
            "name": f"M3 library hours {language.upper()}", "channel_hint": "ANY",
        }, status=201)
        expect(linked["language"] == language and linked["is_default"] == (language == "en"),
               "unexpected linked template language or default")
    expect(author("POST", campaign_path + "/submit", {})["status"] == "PENDING_APPROVAL", "submission failed")
    author("POST", campaign_path + "/approve", {}, status=403)
    approved = manager("POST", campaign_path + "/approve", {})
    expect(approved["status"] == "APPROVED" and approved["audience_count_snapshot"] == 5
           and approved["template_snapshot_status"] == "captured", "campaign approval snapshots are missing")
    expect({row["language"] for row in approved["linked_templates"]} == {"en", "hi"},
           "unexpected approved languages")
    for link in approved["linked_templates"]:
        preview = manager("POST", campaign_path + "/preview", {"template_id": link["template_id"]})
        expect(preview["is_snapshot"] and preview["channel_hint"] == "ANY"
               and preview["content"] == link["content_snapshot"], "approved preview does not match frozen ANY copy")
    print(f"PASS approved campaign {approved['code']}: EN default and HI ANY snapshots, audience count=5", flush=True)
    return manager, campaign_path, member_ids


def verify_distribution(manager, campaign_path, member_ids):
    channels = {"channels": ["EMAIL", "SMS"]}
    readiness = manager("GET", campaign_path + "/provider-readiness")
    expect(readiness["EMAIL"]["provider"] == "mailpit" and readiness["SMS"]["provider"] == "mock",
           "the dispatch demo requires local providers")
    estimate = manager("POST", campaign_path + "/reach-estimate", channels)
    expect(estimate["eligible_segment_count"] == 5 and estimate["unique_reachable_count"] == 5
           and estimate["channels"]["EMAIL"]["reachable_count"] == 5
           and estimate["channels"]["SMS"]["reachable_count"] == 3, "unexpected estimated reach")
    schedule = manager("POST", campaign_path + "/schedule", channels, key="demo-send-now", status=201)
    replay = manager("POST", campaign_path + "/schedule", channels, key="demo-send-now")
    expect(replay["id"] == schedule["id"], "duplicate schedule submission was not replayed")
    run_path = campaign_path + f"/runs/{schedule['occurrences'][0]['id']}"
    run = wait_for(lambda: manager("GET", run_path), lambda row: row["status"] == "COMPLETED", "due campaign run")
    expect(run["membership_count"] == 5, "unexpected saved membership count")
    deliveries = wait_for(lambda: manager("GET", run_path + "/deliveries")["results"],
                          lambda rows: sum(row["status"] == "DELIVERED" for row in rows) == 5,
                          "five confirmed Mailpit receipts")
    expect(len(deliveries) == 10 and sum(row["status"] == "SIMULATED" for row in deliveries) == 3,
           "unexpected delivery outcomes")
    skipped = {row["recipient_id"]: row["reason_code"] for row in deliveries if row["status"] == "SKIPPED"}
    expect(skipped == {member_ids["missing-phone"]: "MISSING_CONTACT", member_ids["no-sms-consent"]: "CHANNEL_CONSENT_MISSING"},
           "unexpected delivery skips")
    fallback = [row for row in deliveries if row["recipient_id"] == member_ids["fallback"]]
    expect(len(fallback) == 2 and all(row["selected_language"] == "en" and row["selection"] == "DEFAULT" for row in fallback),
           "Tamil recipient did not use the approved default")
    print("PASS due run: 5 Mailpit receipts, 3 simulated SMS, 2 SMS skips, 10 unique delivery rows", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-port", type=int, default=18000)
    parser.add_argument("--ai-port", type=int, default=18001)
    parser.add_argument("--reuse-images", action="store_true", help="Use local sandesh-backend and sandesh-ai-service images")
    parser.add_argument("--backend-regression", action="store_true", help="Also run the full Django suite on PostgreSQL")
    parser.add_argument("--milestone-3", action="store_true", help="Run the Phase 1A audience and approval fixture")
    parser.add_argument("--phase-2a", action="store_true", help="Run the isolated two-channel dispatch demo")
    parser.add_argument("--phase-2b", action="store_true", help="Keep an approved local fixture open for the browser walkthrough")
    args = parser.parse_args()
    project = f"sandesh-studio-demo-{secrets.token_hex(4)}"
    service_token = secrets.token_urlsafe(32)
    password = secrets.token_urlsafe(32)
    env = {
        **os.environ, "COMPOSE_DISABLE_ENV_FILE": "1", "M2_API_PORT": str(args.api_port), "M2_AI_PORT": str(args.ai_port),
        "M2_SERVICE_TOKEN": service_token, "M2_DB_PASSWORD": secrets.token_urlsafe(32), "M2_DJANGO_SECRET": secrets.token_urlsafe(48),
    }
    env["M2_BACKEND_IMAGE"] = "sandesh-backend:latest" if args.reuse_images else f"{project}-backend:local"
    env["M2_AI_IMAGE"] = "sandesh-ai-service:latest" if args.reuse_images else f"{project}-ai-service:local"
    directory = Path(__file__).resolve().parent
    command = ["docker", "compose", "-p", project, "-f", str(directory / "studio-demo.compose.yaml")]

    def compose(*arguments, **options):
        return subprocess.run([*command, *arguments], cwd=directory, env=env, check=True, **options)

    startup = ["--no-build"] if args.reuse_images else ["--build"]
    try:
        compose("up", "-d", "--wait", *startup)
        compose("exec", "-T", "backend", "python", "manage.py", "seed_masters", stdout=subprocess.DEVNULL)
        setup = (
            "from apps.accounts.models import User, UserRole, UserStatus\n"
            f"for address, role in [({AUTHOR!r}, UserRole.COMMUNICATION_TEAM), "
            f"({MANAGER!r}, UserRole.CAMPAIGN_MANAGER), ({ADMIN!r}, UserRole.ADMIN)]:\n"
            f"    User.objects.create_user(email=address, password={password!r}, role=role, "
            "status=UserStatus.ACTIVE, full_name=role.label)\n"
        )
        compose("exec", "-T", "backend", "python", "manage.py", "shell", input=setup, text=True, stdout=subprocess.DEVNULL)
        api_url = f"http://127.0.0.1:{args.api_port}/api/v1"
        if args.milestone_3 or args.phase_2a or args.phase_2b:
            manager, campaign_path, member_ids = verify_milestone_3(api_url, password)
            if args.phase_2a:
                verify_distribution(manager, campaign_path, member_ids)
            if args.phase_2b:
                mailpit = compose("port", "mailpit", "8025", capture_output=True, text=True).stdout.strip()
                print(f"Compose project: {project}", flush=True)
                print(f"Backend http://127.0.0.1:{args.api_port} | Mailpit http://{mailpit}", flush=True)
                print(f"Browser path: {campaign_path}?tab=distribution", flush=True)
                print(f"Manager: {MANAGER} | Administrator: {ADMIN} | Author: {AUTHOR}", flush=True)
                print(f"Temporary password for these isolated accounts: {password}", flush=True)
                input("Press Enter after the browser walkthrough to remove the demo stack. ")
        else:
            verify_workflow(api_url, f"http://127.0.0.1:{args.ai_port}", service_token, password)
        quota_check = (
            "from app.limiter import RateLimiter\n"
            "first, second = RateLimiter(), RateLimiter()\n"
            "assert first.check_and_record_attempt()[:2] == (True, 1)\n"
            "assert second.check_and_record_attempt()[:2] == (True, 0)\n"
            "allowed, remaining, retry_after = first.check_and_record_attempt()\n"
            "assert not allowed and remaining == 0 and 0 < retry_after <= 60\n"
            "print('PASS two shared Gemini quota slots across limiter instances on real Redis')\n"
        )
        compose("exec", "-T", "ai-service", "python", "-", input=quota_check, text=True)
        if args.backend_regression:
            compose("exec", "-T", "backend", "python", "-m", "pytest", "-p", "no:cacheprovider", "-q")
    finally:
        compose("down", "--volumes", "--remove-orphans", *(["--rmi", "local"] if not args.reuse_images else []))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, URLError, subprocess.CalledProcessError) as error:
        sys.exit(f"FAIL {error}")

"""Distribution adapters reuse the guarded single-recipient transports."""

import json
import re
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .distribution_models import DeliveryStatus
from .smoke_delivery import (
    NoRedirect, SmokeError, provider_credentials, reserve_channel_attempt, safe_message_id, send_brevo, send_smtp,
)


def submit(provider, choice, reference):
    if provider == "mock":
        return DeliveryStatus.SIMULATED, f"mock-{reference.hex}"
    if provider == "mailpit":
        message_id = f"<{reference.hex}@campaign.sandesh.test>"
        send_smtp(choice.destination, subject=choice.subject, body=choice.body, message_id=message_id)
        return DeliveryStatus.ACCEPTED, message_id
    if provider != "brevo":
        raise SmokeError("provider_disabled")
    credentials = provider_credentials("brevo")
    reserve_channel_attempt("email")
    provider_id = send_brevo(choice.destination, *credentials, subject=choice.subject, body=choice.body,
                             tag=f"sandesh-{reference.hex}")
    return DeliveryStatus.ACCEPTED, safe_message_id(provider_id, (choice.destination, *credentials))


def failure_outcome(error):
    reason = str(error).split(":", 1)[0]
    if reason == "provider_outcome_unknown":
        return DeliveryStatus.UNKNOWN, reason.upper(), False
    if reason.startswith("live_cap_") or reason == "invalid_live_cap":
        return DeliveryStatus.SKIPPED, reason.upper(), False
    confirmed_transient = reason == "provider_rejected_http_429" or bool(re.fullmatch(r"provider_rejected_smtp_4\d\d", reason))
    return DeliveryStatus.FAILED, reason.upper(), confirmed_transient


def lookup(attempt):
    """Return positive receipt evidence. An empty or failed lookup proves nothing."""
    try:
        if attempt.provider == "mailpit":
            query = urlencode({"query": f"message-id:{attempt.reference.hex}@campaign.sandesh.test", "limit": 1})
            req = Request(f"http://mailpit:8025/api/v1/search?{query}")
            with build_opener(NoRedirect()).open(req, timeout=3) as response:
                result = json.loads(response.read(65536))
            if any(row.get("MessageID", "").strip("<>") == f"{attempt.reference.hex}@campaign.sandesh.test"
                   for row in result.get("messages", [])):
                return DeliveryStatus.DELIVERED, f"<{attempt.reference.hex}@campaign.sandesh.test>"
        elif attempt.provider == "brevo":
            return lookup_brevo(attempt)
    except (OSError, ValueError, HTTPException, SmokeError, AttributeError, TypeError):
        return None
    return None


def lookup_brevo(attempt):
    key, sender = provider_credentials("brevo")
    tag = f"sandesh-{attempt.reference.hex}"
    # An uncertain POST may not have returned a provider ID. The unique tag was sent with it.
    filters = {"messageId": attempt.provider_message_id} if attempt.provider_message_id else {"tags": json.dumps([tag])}
    query = urlencode({"limit": 20, "days": 2, **filters})
    req = Request(f"https://api.brevo.com/v3/smtp/statistics/events?{query}", headers={"api-key": key})
    with build_opener(NoRedirect()).open(req, timeout=3) as response:
        result = json.loads(response.read(65536))
    found = {}
    for event in result.get("events", []):
        provider_id = event.get("messageId")
        if event.get("tag") != tag and (not provider_id or provider_id != attempt.provider_message_id):
            continue
        safe_id = safe_message_id(provider_id, (key, sender, event.get("email") or ""))
        found[event.get("event")] = safe_id
    if "delivered" in found:
        return DeliveryStatus.DELIVERED, found["delivered"]
    for name in ("hardBounce", "softBounce", "blocked", "invalid", "error"):
        if name in found:
            return DeliveryStatus.FAILED, found[name]
    for name in ("requests", "request", "sent", "deferred"):
        if name in found:
            return DeliveryStatus.ACCEPTED, found[name]
    return None

"""One-recipient provider probes for the local management command."""

import json
import re
from datetime import datetime, timezone
from http.client import HTTPException
from smtplib import SMTPRecipientsRefused, SMTPResponseException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.mail.backends.smtp import EmailBackend
from django.core.validators import validate_email
from redis import Redis
from redis.exceptions import RedisError

from apps.audience.utils import normalize_phone

SUBJECT = "SANDESH campaign delivery smoke test"
BODY = "SANDESH delivery smoke test. No action is needed."
TIMEOUT = 10


class SmokeError(Exception):
    pass


def destination_for(channel, value):
    value = value.strip()
    if channel == "email" and not re.search(r'[\s,;<>\x00-\x1f\x7f]', value):
        try:
            validate_email(value)
        except ValidationError:
            pass
        else:
            local, domain = value.rsplit("@", 1)
            return f"{local}@{domain.lower()}"
    if channel == "sms" and re.fullmatch(r"\+[1-9][0-9]{6,14}", value):
        try:
            return normalize_phone(value)
        except ValueError:
            pass
    raise SmokeError("invalid_destination")


def check_live_destination(channel, destination, allowlist):
    if channel == "email":
        domain = destination.rsplit("@", 1)[1].rstrip(".")
        synthetic = domain.rsplit(".", 1)[-1] in {"test", "example", "invalid", "localhost"}
    else:
        synthetic = re.fullmatch(r"\+1[2-9][0-9]{2}55501[0-9]{2}", destination)
    if synthetic or destination not in {destination_for(channel, entry) for entry in allowlist}:
        raise SmokeError("destination_not_allowlisted")


def reserve_live_attempt(channel, cap):
    if cap != 1:
        raise SmokeError("live_cap_disabled" if cap == 0 else "invalid_live_cap")
    day = datetime.now(timezone.utc).date().isoformat()
    try:
        with Redis.from_url(settings.REDIS_URL, socket_timeout=3, socket_connect_timeout=3) as redis:
            reserved = redis.set(f"sandesh:campaign-smoke:{channel}:{day}", "1", nx=True, ex=172800)
    except (OSError, RedisError, ValueError):
        raise SmokeError("live_cap_unavailable") from None
    if not reserved:
        raise SmokeError("live_cap_reached")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url, header, key, payload, expected_status):
    request = Request(url, json.dumps(payload).encode(), {
        header: key, "Content-Type": "application/json", "Accept": "application/json",
    }, method="POST")
    try:
        with build_opener(NoRedirect()).open(request, timeout=TIMEOUT) as response:
            if response.status != expected_status:
                raise SmokeError("provider_outcome_unknown")
            data = json.loads(response.read(65536))
    except HTTPError as error:
        error.close()
        reason = "provider_outcome_unknown"
        if 400 <= error.code < 500 and error.code != 408:
            reason = f"provider_rejected_http_{error.code}"
        raise SmokeError(reason) from None
    except (OSError, ValueError, HTTPException):
        raise SmokeError("provider_outcome_unknown") from None
    if not isinstance(data, dict):
        raise SmokeError("provider_outcome_unknown")
    return data


def send_brevo(destination, key, sender):
    result = post_json("https://api.brevo.com/v3/smtp/email", "api-key", key, {
        "sender": {"email": sender, "name": "SANDESH"}, "to": [{"email": destination}],
        "subject": SUBJECT, "textContent": BODY,
    }, 201)
    return result.get("messageId")


def send_textbee(destination, key, device):
    result = post_json("https://api.textbee.dev/api/v1/gateway/send-sms", "x-api-key", key, {
        "recipients": [destination], "message": BODY, "deviceId": device,
    }, 200).get("data")
    if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
        raise SmokeError("provider_outcome_unknown")
    if not result["success"]:
        raise SmokeError("provider_rejected")
    return result.get("smsBatchId")


def send_smtp(destination, *, gmail_address="", gmail_password=""):
    if gmail_address:
        host, port, sender = "smtp.gmail.com", 587, gmail_address
    else:
        host, port, sender = "mailpit", 1025, "campaign-smoke@sandesh.test"
    connection = EmailBackend(host=host, port=port, username=gmail_address, password=gmail_password,
                              use_tls=bool(gmail_address), use_ssl=False, timeout=TIMEOUT)
    try:
        if EmailMessage(SUBJECT, BODY, sender, [destination], connection=connection).send() != 1:
            raise SmokeError("provider_rejected")
    except SMTPResponseException as error:
        raise SmokeError(f"provider_rejected_smtp_{error.smtp_code}") from None
    except SMTPRecipientsRefused:
        raise SmokeError("provider_rejected_recipient") from None
    except OSError:
        raise SmokeError("provider_outcome_unknown") from None


def safe_message_id(value, sensitive):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9@._<>+\-]{1,255}", value):
        return ""
    if any(item and item.lower() in value.lower() for item in sensitive):
        return ""
    return value

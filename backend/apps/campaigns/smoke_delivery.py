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
SMOKE_PROVIDERS = {"email": {"mailpit", "brevo", "gmail"}, "sms": {"mock", "textbee"}}
CREDENTIALS = {
    "brevo": ("CAMPAIGN_BREVO_API_KEY", "CAMPAIGN_BREVO_SENDER_EMAIL"),
    "textbee": ("CAMPAIGN_TEXTBEE_API_KEY", "CAMPAIGN_TEXTBEE_DEVICE_ID"),
    "gmail": ("CAMPAIGN_GMAIL_ADDRESS", "CAMPAIGN_GMAIL_APP_PASSWORD"),
}


class SmokeError(Exception):
    pass


def destination_for(channel, value):
    value = (value or "").strip()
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


def send_brevo(destination, key, sender, *, subject=SUBJECT, body=BODY, tag=None):
    payload = {
        "sender": {"email": sender, "name": "SANDESH"}, "to": [{"email": destination}],
        "subject": subject, "textContent": body,
    }
    if tag:
        payload["tags"] = [tag]
    result = post_json("https://api.brevo.com/v3/smtp/email", "api-key", key, payload, 201)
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


def send_smtp(destination, *, gmail_address="", gmail_password="", subject=SUBJECT, body=BODY, message_id=None):
    if gmail_address:
        host, port, sender = "smtp.gmail.com", 587, gmail_address
    else:
        host, port, sender = "mailpit", 1025, destination_for("email", settings.CAMPAIGN_MAILPIT_SENDER_EMAIL)
    connection = EmailBackend(host=host, port=port, username=gmail_address, password=gmail_password,
                              use_tls=bool(gmail_address), use_ssl=False, timeout=TIMEOUT)
    try:
        headers = {"Message-ID": message_id} if message_id else None
        if EmailMessage(subject, body, sender, [destination], connection=connection, headers=headers).send() != 1:
            raise SmokeError("provider_rejected")
    except SMTPResponseException as error:
        raise SmokeError(f"provider_rejected_smtp_{error.smtp_code}") from None
    except SMTPRecipientsRefused as error:
        code, _ = error.recipients.get(destination, (550, None))
        raise SmokeError(f"provider_rejected_smtp_{code}") from None
    except OSError:
        raise SmokeError("provider_outcome_unknown") from None


def safe_message_id(value, sensitive):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9@._<>+\-]{1,255}", value):
        return ""
    if any(item and item.lower() in value.lower() for item in sensitive):
        return ""
    return value


def configured_provider(channel):
    return getattr(settings, f"CAMPAIGN_{channel.upper()}_PROVIDER").strip().lower()


def provider_credentials(provider):
    keys = CREDENTIALS.get(provider, ())
    values = tuple(getattr(settings, key).strip() for key in keys)
    missing = [key for key, value in zip(keys, values) if not value]
    if missing:
        raise SmokeError(f"missing_credentials:{','.join(missing)}")
    if provider == "brevo":
        destination_for("email", values[1])
    elif provider == "gmail":
        destination_for("email", values[0])
    return values


def live_destination_allowed(channel, destination):
    check_live_destination(channel, destination, getattr(settings, f"CAMPAIGN_{channel.upper()}_LIVE_ALLOWLIST"))


def reserve_channel_attempt(channel):
    reserve_live_attempt(channel, getattr(settings, f"CAMPAIGN_{channel.upper()}_LIVE_DAILY_CAP"))


def run_probe(channel, value, *, send=False, sms_mock_only=False):
    provider = configured_provider(channel)
    if provider not in SMOKE_PROVIDERS[channel]:
        raise SmokeError("invalid_provider")
    if sms_mock_only and channel == "sms" and provider != "mock":
        raise SmokeError("provider_disabled")
    destination = destination_for(channel, value)
    if provider in CREDENTIALS:
        live_destination_allowed(channel, destination)
    credentials = provider_credentials(provider)
    if not send:
        return {"result": "dry_run"}
    if provider in CREDENTIALS:
        reserve_channel_attempt(channel)
    message_id = None
    if provider == "brevo":
        message_id = send_brevo(destination, *credentials)
    elif provider == "textbee":
        message_id = send_textbee(destination, *credentials)
    elif provider == "gmail":
        send_smtp(destination, gmail_address=credentials[0], gmail_password=credentials[1])
    elif provider == "mailpit":
        send_smtp(destination)
    result = {"result": "simulated" if provider == "mock" else "accepted"}
    message_id = safe_message_id(message_id, (destination, *credentials))
    if message_id:
        result["provider_message_id"] = message_id
    return result

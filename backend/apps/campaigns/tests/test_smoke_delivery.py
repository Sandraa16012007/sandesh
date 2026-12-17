import io
import json
import os
import time
from unittest.mock import MagicMock, Mock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from redis.exceptions import ConnectionError as RedisConnectionError

from apps.campaigns import smoke_delivery
from apps.campaigns.management.commands.smoke_campaign_delivery import Command

EMAIL = "test-inbox@example.org"
PHONE = "+447911123456"


def run(*args):
    output = io.StringIO()
    call_command(Command(stdout=output, stderr=output), *args)
    return output.getvalue().strip()


@pytest.fixture(autouse=True)
def configuration(settings, monkeypatch):
    settings.CAMPAIGN_EMAIL_PROVIDER = "mailpit"
    settings.CAMPAIGN_SMS_PROVIDER = "mock"
    settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST = [EMAIL]
    settings.CAMPAIGN_SMS_LIVE_ALLOWLIST = [PHONE]
    settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP = 1
    settings.CAMPAIGN_SMS_LIVE_DAILY_CAP = 1
    settings.CAMPAIGN_BREVO_API_KEY = "brevo-secret"
    settings.CAMPAIGN_BREVO_SENDER_EMAIL = "sender@example.org"
    settings.CAMPAIGN_TEXTBEE_API_KEY = "textbee-secret"
    settings.CAMPAIGN_TEXTBEE_DEVICE_ID = "device-test-id"
    settings.CAMPAIGN_GMAIL_ADDRESS = "already-owned@gmail.com"
    settings.CAMPAIGN_GMAIL_APP_PASSWORD = "gmail-secret"
    https = MagicMock()
    monkeypatch.setattr(smoke_delivery, "build_opener", lambda *handlers: https)
    redis_factory = MagicMock()
    monkeypatch.setattr(smoke_delivery.Redis, "from_url", redis_factory)
    return https.open, redis_factory


def response(open_request, status, data):
    reply = open_request.return_value.__enter__.return_value = Mock(status=status)
    reply.read.return_value = json.dumps(data).encode()


def test_defaults_and_mock_output(monkeypatch, configuration):
    smtp = Mock()
    monkeypatch.setattr(smoke_delivery, "EmailBackend", smtp)
    assert run("email", "--to", EMAIL) == "mode=mailpit channel=email result=dry_run"
    assert run("sms", "--to", PHONE) == "mode=mock channel=sms result=dry_run"
    assert run("sms", "--to", PHONE, "--send") == "mode=mock channel=sms result=simulated"
    smtp.assert_not_called()
    for dependency in configuration:
        dependency.assert_not_called()


@pytest.mark.parametrize("channel,provider,destination,missing", [
    ("email", "brevo", EMAIL, "CAMPAIGN_BREVO_API_KEY"),
    ("email", "brevo", EMAIL, "CAMPAIGN_BREVO_SENDER_EMAIL"),
    ("sms", "textbee", PHONE, "CAMPAIGN_TEXTBEE_API_KEY"),
    ("sms", "textbee", PHONE, "CAMPAIGN_TEXTBEE_DEVICE_ID"),
])
def test_missing_credentials(settings, configuration, channel, provider, destination, missing):
    setattr(settings, f"CAMPAIGN_{channel.upper()}_PROVIDER", provider)
    setattr(settings, missing, "")
    with pytest.raises(CommandError, match=f"missing_credentials:{missing}"):
        run(channel, "--to", destination, "--send")
    for dependency in configuration:
        dependency.assert_not_called()


@pytest.mark.parametrize("channel,provider,destination,allowlist", [
    ("email", "brevo", EMAIL, []),
    ("email", "brevo", EMAIL, ["other@example.org"]),
    ("email", "brevo", "m3-english@example.test", ["m3-english@example.test"]),
    ("sms", "textbee", "+12025550101", ["+12025550101"]),
])
def test_rejected_destination(settings, configuration, channel, provider, destination, allowlist):
    setattr(settings, f"CAMPAIGN_{channel.upper()}_PROVIDER", provider)
    setattr(settings, f"CAMPAIGN_{channel.upper()}_LIVE_ALLOWLIST", allowlist)
    with pytest.raises(CommandError, match="destination_not_allowlisted") as error:
        run(channel, "--to", destination, "--send")
    assert destination not in str(error.value)
    for dependency in configuration:
        dependency.assert_not_called()


@pytest.mark.parametrize("destination_args,reason", [
    (["--to", f"{EMAIL},other@example.org"], "invalid_destination"),
    (["--to", EMAIL, "--to", EMAIL], "exactly_one_destination_required"),
])
def test_single_recipient(configuration, destination_args, reason):
    with pytest.raises(CommandError, match=reason):
        run("email", *destination_args, "--send")
    for dependency in configuration:
        dependency.assert_not_called()


def test_extra_unflagged_recipient_is_not_echoed():
    with pytest.raises(CommandError, match="invalid_arguments") as error:
        run("email", "--to", EMAIL, "second-inbox@example.org", "--send")
    assert "second-inbox@example.org" not in str(error.value)


def test_brevo_dry_run_and_acceptance(settings, configuration):
    settings.CAMPAIGN_EMAIL_PROVIDER = "brevo"
    opened, redis = configuration
    assert run("email", "--to", EMAIL) == "mode=brevo channel=email result=dry_run"
    opened.assert_not_called()
    redis.assert_not_called()

    response(opened, 201, {"messageId": "<message-123@relay.example.org>"})
    assert run("email", "--to", EMAIL, "--send") == (
        "mode=brevo channel=email result=accepted provider_message_id=<message-123@relay.example.org>"
    )
    request = opened.call_args.args[0]
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.get_header("Api-key") == settings.CAMPAIGN_BREVO_API_KEY
    assert json.loads(request.data) == {
        "sender": {"name": "SANDESH", "email": settings.CAMPAIGN_BREVO_SENDER_EMAIL},
        "to": [{"email": EMAIL}], "subject": smoke_delivery.SUBJECT, "textContent": smoke_delivery.BODY,
    }
    redis.return_value.__enter__.return_value.set.assert_called_once()


def test_textbee_acceptance(settings, configuration):
    settings.CAMPAIGN_SMS_PROVIDER = "textbee"
    opened, _ = configuration
    response(opened, 200, {"data": {"success": True, "smsBatchId": "batch-123", "recipientCount": 1}})
    assert run("sms", "--to", PHONE, "--send") == (
        "mode=textbee channel=sms result=accepted provider_message_id=batch-123"
    )
    request = opened.call_args.args[0]
    assert request.full_url == "https://api.textbee.dev/api/v1/gateway/send-sms"
    assert request.get_header("X-api-key") == settings.CAMPAIGN_TEXTBEE_API_KEY
    assert json.loads(request.data) == {
        "recipients": [PHONE], "message": smoke_delivery.BODY, "deviceId": settings.CAMPAIGN_TEXTBEE_DEVICE_ID,
    }


@pytest.mark.parametrize("failure,reason", [
    (401, "provider_rejected_http_401"),
    (429, "provider_rejected_http_429"),
    (503, "provider_outcome_unknown"),
    (302, "provider_outcome_unknown"),
    (None, "provider_outcome_unknown"),
])
def test_provider_error_does_not_echo_sensitive_details(settings, configuration, failure, reason):
    settings.CAMPAIGN_EMAIL_PROVIDER = "brevo"
    opened, redis = configuration
    private = f"{EMAIL} {settings.CAMPAIGN_BREVO_API_KEY}"
    opened.side_effect = (
        HTTPError("https://api.brevo.com/v3/smtp/email", failure, private, {}, io.BytesIO(private.encode()))
        if failure else TimeoutError(private)
    )
    with pytest.raises(CommandError, match=reason) as error:
        run("email", "--to", EMAIL, "--send")
    assert EMAIL not in str(error.value) and settings.CAMPAIGN_BREVO_API_KEY not in str(error.value)
    opened.assert_called_once()
    # An uncertain result still uses up the UTC day's attempt.
    redis.return_value.__enter__.return_value.set.assert_called_once()


def test_textbee_can_decline_a_200_and_provider_id_is_filtered(settings, configuration):
    settings.CAMPAIGN_SMS_PROVIDER = "textbee"
    opened, _ = configuration
    response(opened, 200, {"data": {"success": False, "message": PHONE}})
    with pytest.raises(CommandError, match="provider_rejected"):
        run("sms", "--to", PHONE, "--send")
    response(opened, 200, {"data": {"success": True, "smsBatchId": PHONE}})
    assert run("sms", "--to", PHONE, "--send") == "mode=textbee channel=sms result=accepted"


@pytest.mark.parametrize("cap,unavailable,reason", [
    (0, False, "live_cap_disabled"),
    (2, False, "invalid_live_cap"),
    (1, False, "live_cap_reached"),
    (1, True, "live_cap_unavailable"),
])
def test_live_cap_fails_closed(settings, configuration, cap, unavailable, reason):
    settings.CAMPAIGN_EMAIL_PROVIDER = "brevo"
    settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP = cap
    opened, redis = configuration
    reservation = redis.return_value.__enter__.return_value.set
    reservation.return_value = None
    if unavailable:
        reservation.side_effect = RedisConnectionError("private connection details")
    with pytest.raises(CommandError, match=reason):
        run("email", "--to", EMAIL, "--send")
    opened.assert_not_called()


def test_gmail_uses_campaign_credentials(settings, monkeypatch):
    settings.CAMPAIGN_EMAIL_PROVIDER = "gmail"
    settings.EMAIL_HOST_USER = "account-mail-user"
    smtp = Mock()
    smtp.return_value.send_messages.return_value = 1
    monkeypatch.setattr(smoke_delivery, "EmailBackend", smtp)
    assert run("email", "--to", EMAIL, "--send") == "mode=gmail channel=email result=accepted"
    assert smtp.call_args.kwargs["host"] == "smtp.gmail.com"
    assert smtp.call_args.kwargs["username"] == settings.CAMPAIGN_GMAIL_ADDRESS
    assert smtp.call_args.kwargs["password"] == settings.CAMPAIGN_GMAIL_APP_PASSWORD


@pytest.mark.skipif(os.environ.get("RUN_MAILPIT_SMOKE_TEST") != "1", reason="requires local Compose Mailpit")
def test_mailpit_receives_fixed_copy(settings):
    settings.EMAIL_HOST = "unreachable.invalid"
    settings.EMAIL_USE_TLS = True
    destination = f"campaign-smoke-{uuid4().hex}@example.test"
    assert run("email", "--to", destination, "--send") == "mode=mailpit channel=email result=accepted"
    search = urlencode({"query": f"to:{destination}"})
    for _ in range(20):
        with urlopen(f"http://mailpit:8025/api/v1/search?{search}", timeout=3) as reply:
            messages = json.load(reply)["messages"]
        if messages:
            break
        time.sleep(0.25)
    assert len(messages) == 1
    with urlopen(f"http://mailpit:8025/api/v1/message/{messages[0]['ID']}", timeout=3) as reply:
        message = json.load(reply)
    assert message["Subject"] == smoke_delivery.SUBJECT
    assert message["Text"].strip() == smoke_delivery.BODY
    assert message["From"]["Address"] == settings.CAMPAIGN_MAILPIT_SENDER_EMAIL

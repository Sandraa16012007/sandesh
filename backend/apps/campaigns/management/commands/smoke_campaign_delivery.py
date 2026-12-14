from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.campaigns.smoke_delivery import (
    SmokeError,
    check_live_destination,
    destination_for,
    reserve_live_attempt,
    safe_message_id,
    send_brevo,
    send_smtp,
    send_textbee,
)

PROVIDERS = {"email": {"mailpit", "brevo", "gmail"}, "sms": {"mock", "textbee"}}
CREDENTIALS = {
    "brevo": ("CAMPAIGN_BREVO_API_KEY", "CAMPAIGN_BREVO_SENDER_EMAIL"),
    "textbee": ("CAMPAIGN_TEXTBEE_API_KEY", "CAMPAIGN_TEXTBEE_DEVICE_ID"),
    "gmail": ("CAMPAIGN_GMAIL_ADDRESS", "CAMPAIGN_GMAIL_APP_PASSWORD"),
}


class Command(BaseCommand):
    help = "Smoke-test campaign delivery for one destination. Defaults to a dry run."
    requires_system_checks = []

    def create_parser(self, prog_name, subcommand, **kwargs):
        parser = super().create_parser(prog_name, subcommand, **kwargs)

        def invalid_arguments(_message):
            # argparse can include raw arguments in errors about extra recipients.
            message = "result=failed reason=invalid_arguments (see --help)"
            if parser.called_from_command_line:
                parser.exit(2, f"{message}\n")
            raise CommandError(message)

        parser.error = invalid_arguments
        return parser

    def add_arguments(self, parser):
        parser.add_argument("channel", choices=PROVIDERS)
        parser.add_argument("--to", required=True, action="append", help="One email address or E.164 number.")
        parser.add_argument("--send", action="store_true", help="Actually submit the fixed smoke test message.")

    def handle(self, *args, **options):
        channel = options["channel"]
        prefix = f"CAMPAIGN_{channel.upper()}"
        provider = getattr(settings, f"{prefix}_PROVIDER").strip().lower()
        if provider not in PROVIDERS[channel]:
            raise CommandError(f"mode=unknown channel={channel} result=rejected reason=invalid_provider")
        mode = f"mode={provider} channel={channel}"
        try:
            if len(options["to"]) != 1:
                raise SmokeError("exactly_one_destination_required")
            destination = destination_for(channel, options["to"][0])
            if provider in CREDENTIALS:
                check_live_destination(channel, destination, getattr(settings, f"{prefix}_LIVE_ALLOWLIST"))
                credentials = tuple(getattr(settings, key).strip() for key in CREDENTIALS[provider])
                if not all(credentials):
                    missing = ",".join(key for key, value in zip(CREDENTIALS[provider], credentials) if not value)
                    raise SmokeError(f"missing_credentials:{missing}")
                if provider == "brevo":
                    destination_for("email", credentials[1])
                elif provider == "gmail":
                    destination_for("email", credentials[0])
            else:
                credentials = ()

            if not options["send"]:
                self.stdout.write(f"{mode} result=dry_run")
                return

            message_id = None
            if provider in CREDENTIALS:
                reserve_live_attempt(channel, getattr(settings, f"{prefix}_LIVE_DAILY_CAP"))
            if provider == "brevo":
                message_id = send_brevo(destination, *credentials)
            elif provider == "textbee":
                message_id = send_textbee(destination, *credentials)
            elif provider == "gmail":
                send_smtp(destination, gmail_address=credentials[0], gmail_password=credentials[1])
            elif provider == "mailpit":
                send_smtp(destination)
        except SmokeError as error:
            raise CommandError(f"{mode} result=failed reason={error}") from None

        result = "simulated" if provider == "mock" else "accepted"
        message_id = safe_message_id(message_id, (destination, *credentials))
        suffix = f" provider_message_id={message_id}" if message_id else ""
        self.stdout.write(f"{mode} result={result}{suffix}")

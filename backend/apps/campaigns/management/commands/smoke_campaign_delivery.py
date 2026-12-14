from django.core.management.base import BaseCommand, CommandError

from apps.campaigns.smoke_delivery import SMOKE_PROVIDERS, SmokeError, configured_provider, run_probe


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
        parser.add_argument("channel", choices=SMOKE_PROVIDERS)
        parser.add_argument("--to", required=True, action="append", help="One email address or E.164 number.")
        parser.add_argument("--send", action="store_true", help="Actually submit the fixed smoke test message.")

    def handle(self, *args, **options):
        channel = options["channel"]
        provider = configured_provider(channel)
        if provider not in SMOKE_PROVIDERS[channel]:
            raise CommandError(f"mode=unknown channel={channel} result=rejected reason=invalid_provider")
        mode = f"mode={provider} channel={channel}"
        try:
            if len(options["to"]) != 1:
                raise SmokeError("exactly_one_destination_required")
            result = run_probe(channel, options["to"][0], send=options["send"])
        except SmokeError as error:
            raise CommandError(f"{mode} result=failed reason={error}") from None
        self.stdout.write(f"{mode} " + " ".join(f"{key}={value}" for key, value in result.items()))

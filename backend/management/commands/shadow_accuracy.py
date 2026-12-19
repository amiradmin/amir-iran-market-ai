import json

from django.core.management.base import BaseCommand

from backend.intraday.shadow import predict, report


class Command(BaseCommand):
    help = "Report paired bid-direction accuracy by option type and horizon."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--origin", type=int, help="Collector only: score fresh open trials")
        group.add_argument("--contract", help="Optional Trial.contract hash")

    def handle(self, *args, **options):
        if options["origin"] is not None:
            count = predict(options["origin"])
            self.stdout.write(f"shadow origin={options['origin']} paired={count}")
        else:
            self.stdout.write(json.dumps(report(options["contract"]), indent=2))

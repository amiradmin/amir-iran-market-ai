from django.core.management.base import BaseCommand
from django.utils import timezone

from backend.decision_store import record_experimental_signals, scan_watchlist
from backend.instruments import instrument_reference


class Command(BaseCommand):
    help = "Persist prospective experimental WATCH signals from the currently available snapshots."

    def handle(self, *args, **options):
        rows, snapshots = scan_watchlist(timezone.now())
        count = record_experimental_signals(rows, snapshots, instrument_reference())
        self.stdout.write(f"Saved {count} new prospective experimental signals.")

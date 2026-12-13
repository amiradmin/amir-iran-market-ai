from __future__ import annotations

from datetime import datetime
import json

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Min, Q
from django.utils import timezone

from backend.evaluation import PaperOutcome, chronological_report
from backend.models import SignalOutcome


class Command(BaseCommand):
    help = "Report chronological paper outcomes for one frozen strategy version."

    def add_arguments(self, parser):
        parser.add_argument("--strategy", required=True)
        parser.add_argument("--rule-version", required=True)
        parser.add_argument("--split", required=True)
        parser.add_argument("--through", required=True)

    def handle(self, *args, **options):
        try:
            split = datetime.fromisoformat(options["split"])
            through = datetime.fromisoformat(options["through"])
            if split.tzinfo is None or through.tzinfo is None or split >= through or through > timezone.now():
                raise ValueError("Provide offset-aware, ordered cutoffs ending at or before now")
        except ValueError as error:
            raise CommandError(str(error)) from error

        outcomes = SignalOutcome.objects.filter(
            signal__strategy=options["strategy"], signal__version=options["rule_version"],
            recorded_at__lte=through, execution_assumption="MANUAL_PAPER_FILL",
        ).select_related("signal__snapshot").annotate(
            entry_at=Min("signal__fills__recorded_at", filter=Q(signal__fills__side="BUY", signal__fills__filled_quantity__gt=0))
        )
        rows = [
            PaperOutcome(item.signal.snapshot.retrieved_at, item.signal.created_at, item.entry_at, item.closed_at,
                         item.recorded_at, item.net_irr, item.fees_irr, item.cost_irr)
            for item in outcomes if item.entry_at is not None
        ]
        self.stdout.write(json.dumps(chronological_report(rows, split, through), indent=2))

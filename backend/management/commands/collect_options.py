import os
import subprocess
import sys
import time
from threading import Thread
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections, transaction
from backend.options_history import collect_once

class Command(BaseCommand):
    help = "Persist timestamped bulk options observations (no order execution)."

    shadow_worker = None

    def start_shadow(self, origin):
        # A native ML failure or timeout must never interrupt the market loop.
        if self.shadow_worker and self.shadow_worker.is_alive():
            self.stderr.write("Shadow worker busy, skipping snapshot")
            return

        def run():
            try:
                subprocess.run(
                    [sys.executable, "-m", "django", "shadow_accuracy", "--origin", str(origin)],
                    env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
                    timeout=45, check=True,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                self.stderr.write(f"Shadow evaluation failed: {type(exc).__name__}")

        self.shadow_worker = Thread(target=run, daemon=True)
        self.shadow_worker.start()

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")
        parser.add_argument("--interval", type=int, default=60)

    def handle(self, *args, **options):
        interval = options["interval"]
        if not 60 <= interval <= 3600:
            raise CommandError("interval must be 60–3600 seconds")
        while True:
            start = time.monotonic()
            close_old_connections()
            try:
                result = collect_once()
                if result:
                    record, created = result
                    from backend.intraday.engine import advance
                    try:
                        # Revisit a persisted snapshot after an interrupted evaluation.
                        # The learner checkpoint rejects already processed snapshots.
                        try:
                            cycle = advance(record)
                        except DatabaseError:
                            close_old_connections()
                            time.sleep(2)
                            cycle = advance(record)
                        if options["loop"] and cycle and cycle["forecasts"]:
                            transaction.on_commit(
                                lambda pk=record.pk: self.start_shadow(pk), robust=True)
                        details = (f"phase={cycle['reason']} forecasts={cycle['forecasts']} "
                                   f"net={cycle['net_estimates']} active={cycle['active']} "
                                   f"completed={cycle['completed']}") if cycle else "phase=STALE_OR_PROCESSED"
                        self.stdout.write(f"snapshot={record.pk} created={created} contracts={len(record.rows)} "
                                          f"retrieved={record.retrieved_at.isoformat()} {details}")
                    except Exception as exc:
                        self.stderr.write(f"Intraday evaluation failed: {type(exc).__name__}")
                        if not options["loop"]:
                            raise CommandError("Intraday evaluation failed") from exc
                else:
                    self.stderr.write("No fresh nonempty options observation")
                    if not options["loop"]:
                        raise CommandError("No fresh nonempty options observation")
            except DatabaseError:
                self.stderr.write("Options persistence failed")
                if not options["loop"]:
                    raise CommandError("Options persistence failed")
            finally:
                close_old_connections()
            if not options["loop"]:
                return
            time.sleep(max(1, interval - (time.monotonic() - start)))

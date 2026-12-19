import time
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections
from backend.options_history import collect_once

class Command(BaseCommand):
    help = "Persist timestamped bulk options observations (no order execution)."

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
                    if created:
                        from backend.intraday.engine import advance
                        try:
                            advance(record)
                        except Exception as exc:
                            self.stderr.write(f"Intraday evaluation failed: {type(exc).__name__}")
                            if not options["loop"]:
                                raise CommandError("Intraday evaluation failed") from exc
                    self.stdout.write(f"snapshot={record.pk} created={created} contracts={len(record.rows)} retrieved={record.retrieved_at.isoformat()}")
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

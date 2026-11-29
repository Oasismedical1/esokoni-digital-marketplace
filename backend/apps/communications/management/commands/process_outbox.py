import time

from django.core.management.base import BaseCommand

from apps.communications.services.delivery_service import process_due


class Command(BaseCommand):
    help = ("Send waiting e-mail/SMS/WhatsApp/push messages and retry failed ones. Run every minute "
            "(Task Scheduler / cron) when Celery is not used, or keep it running with --loop.")

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Keep running, checking every --every seconds")
        parser.add_argument("--every", type=int, default=15)

    def handle(self, *args, **opts):
        while True:
            r = process_due()
            if opts["verbosity"] and (any(r.values()) or not opts["loop"]):
                self.stdout.write(f"Outbox: sent {r.get('sent', 0)}, retrying {r.get('retrying', 0)}, "
                                  f"failed {r.get('failed', 0)}, cancelled {r.get('cancelled', 0)}, "
                                  f"rescued {r.get('rescued', 0)}.")
            if not opts["loop"]:
                return
            time.sleep(max(5, opts["every"]))

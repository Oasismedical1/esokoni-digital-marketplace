from django.core.management.base import BaseCommand

from apps.administration.services import risk


class Command(BaseCommand):
    help = "Look for suspicious patterns and raise risk alerts for staff (run hourly or daily)."

    def handle(self, *args, **options):
        n = risk.scan()
        self.stdout.write(self.style.SUCCESS(f"New risk alerts: {n}"))

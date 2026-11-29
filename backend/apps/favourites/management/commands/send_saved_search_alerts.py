from django.core.management.base import BaseCommand

from apps.favourites.alerts import run_saved_search_alerts


class Command(BaseCommand):
    help = "Notify users of new ads matching their saved searches. Run every few hours."

    def handle(self, *args, **options):
        sent = run_saved_search_alerts()
        self.stdout.write(self.style.SUCCESS(f"Saved-search alerts sent: {sent}"))

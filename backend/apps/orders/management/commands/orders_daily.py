from django.core.management.base import BaseCommand

from apps.orders.services import daily


class Command(BaseCommand):
    help = "Close orders the seller never answered and confirm old handed-over orders. Run daily."

    def handle(self, *args, **options):
        r = daily()
        self.stdout.write(self.style.SUCCESS(f"Orders closed (no answer): {r['cancelled']}. "
                                             f"Confirmed automatically: {r['completed']}."))

from django.core.management.base import BaseCommand

from apps.listings import services


class Command(BaseCommand):
    help = "Expire listings past their end date and remind sellers 7 and 3 days before. Run daily."

    def handle(self, *args, **options):
        reminded = services.remind_expiring()
        expired = services.expire_due()
        self.stdout.write(self.style.SUCCESS(f"Reminders sent: {reminded}. Listings expired: {expired}."))

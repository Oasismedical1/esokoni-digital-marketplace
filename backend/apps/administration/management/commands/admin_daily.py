from django.core.management.base import BaseCommand

from apps.administration.services import accounts, privacy, risk, verification


class Command(BaseCommand):
    help = ("Run once a day: end timed suspensions, expire old verifications, scan for risks "
            "and delete data past its retention period.")

    def handle(self, *args, **options):
        lifted = accounts.lift_expired()
        expired = verification.expire_due()
        alerts = risk.scan()
        cleaned = privacy.retention_cleanup()
        self.stdout.write(self.style.SUCCESS(
            f"Restrictions ended: {lifted}. Verifications expired: {expired}. New risk alerts: {alerts}. "
            f"Retention clean-up: {cleaned}."))

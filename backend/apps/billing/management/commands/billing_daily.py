from django.core.management.base import BaseCommand

from apps.billing.services import promotions, reconciliation


class Command(BaseCommand):
    help = "Run once a day: reminders, expiry of packages and promotions, stale invoices, payment re-checks."

    def handle(self, *args, **options):
        checked = reconciliation.reconcile_pending()
        reminders = reconciliation.send_renewal_reminders()
        subs = reconciliation.expire_subscriptions()
        promos = promotions.expire_due()
        stale = reconciliation.cancel_stale_invoices()
        self.stdout.write(self.style.SUCCESS(
            f"Payments re-checked: {checked}. Renewal reminders: {reminders}. Packages expired: {subs}. "
            f"Promotions expired: {promos}. Unpaid invoices cancelled: {stale}."))

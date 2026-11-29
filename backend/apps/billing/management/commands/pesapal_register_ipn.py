from django.core.management.base import BaseCommand, CommandError

from apps.billing.services import pesapal


class Command(BaseCommand):
    help = "Register ESOKONI's IPN address with Pesapal and print the IPN id to put in .env as PESAPAL_IPN_ID."

    def add_arguments(self, parser):
        parser.add_argument("url", help="Public https address, e.g. https://api.esokoni.ug/api/v1/billing/pesapal/ipn/")

    def handle(self, *args, **options):
        url = options["url"]
        if not url.startswith("https://"):
            self.stdout.write(self.style.WARNING("Pesapal needs a public https address (localhost will not work)."))
        try:
            resp = pesapal.register_ipn(url, "POST")
        except pesapal.PesapalError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"Registered. Add this line to .env:\nPESAPAL_IPN_ID={resp.get('ipn_id')}"))

from django.core.management.base import BaseCommand, CommandError

from apps.communications.providers.base import Message, get_provider
from apps.communications.services.sms_service import default_prefix, normalize_phone


class Command(BaseCommand):
    help = "Send one test message straight through a provider: comms_test --channel sms --to 0772123456"

    def add_arguments(self, parser):
        parser.add_argument("--channel", required=True, choices=["email", "sms", "whatsapp", "push"])
        parser.add_argument("--to", required=True, help="E-mail, phone number, or device token")
        parser.add_argument("--template", default="", help="WhatsApp: approved template name")

    def handle(self, *args, **o):
        p = get_provider(o["channel"])
        if p is None:
            raise CommandError(f"{o['channel']} is switched off (COMMS_{o['channel'].upper()}_PROVIDER / admin).")
        to = o["to"]
        if o["channel"] in ("sms", "whatsapp"):
            to = normalize_phone(to, default_prefix())
        if o["channel"] == "push":
            to = [to]
        msg = Message(channel=o["channel"], to=to, subject="ESOKONI test message",
                      text="This is a test message from ESOKONI.", html="<p>This is a test message from ESOKONI.</p>",
                      data={"template": o["template"], "params": ["Test", "This is a test message from ESOKONI."]})
        self.stdout.write(f"Provider: {p.name} (credentials present: {p.configured()})")
        r = p.send(msg)
        if r.ok:
            self.stdout.write(self.style.SUCCESS(f"Accepted. Provider message id: {r.message_id}"))
        else:
            raise CommandError(f"Refused: {r.error} (temporary: {r.temporary})")

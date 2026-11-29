"""E-mail through Django's mail system: SMTP or any transactional service with an SMTP
relay (Brevo, Mailgun, Amazon SES, Zoho ...). Settings come from .env:
EMAIL_BACKEND, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS,
DEFAULT_FROM_EMAIL. Use a verified sending domain with SPF, DKIM and DMARC records."""
import smtplib
import socket
from email.utils import make_msgid

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection

from .base import Provider, Result


class DjangoEmailProvider(Provider):
    name = "django"
    channel = "email"

    def __init__(self, sender_id="", options=None):
        self.sender = sender_id or getattr(settings, "DEFAULT_FROM_EMAIL", None)
        self.options = options or {}

    def configured(self):
        backend = getattr(settings, "EMAIL_BACKEND", "")
        if "smtp" in backend:
            return bool(getattr(settings, "EMAIL_HOST", "")) and "localhost" not in str(self.sender)
        return True

    def send(self, message):
        domain = str(self.sender).rsplit("@", 1)[-1].strip("> ") or "esokoni.local"
        msgid = make_msgid(domain=domain)
        headers = {"Message-ID": msgid}
        if message.reference:
            headers["X-ESOKONI-Ref"] = message.reference
        reply_to = self.options.get("reply_to")
        mail = EmailMultiAlternatives(subject=message.subject[:200], body=message.text, from_email=self.sender,
                                      to=[message.to], headers=headers, reply_to=[reply_to] if reply_to else None,
                                      connection=get_connection(fail_silently=False))
        if message.html:
            mail.attach_alternative(message.html, "text/html")
        try:
            mail.send()
        except smtplib.SMTPRecipientsRefused as exc:
            return Result(ok=False, error=f"address refused: {list(exc.recipients)[:1]}"[:200], status="refused")
        except smtplib.SMTPResponseException as exc:
            return Result(ok=False, temporary=400 <= exc.smtp_code < 500, error=f"SMTP {exc.smtp_code}", status="error")
        except (smtplib.SMTPException, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
            return Result(ok=False, temporary=True, error=f"{type(exc).__name__}: {exc}"[:200], status="error")
        return Result(ok=True, message_id=msgid.strip("<>"), status="sent")

"""Warnings shown by `python manage.py check --deploy` when communications are not live-ready."""
from django.conf import settings
from django.core.checks import Warning, register


@register("communications", deploy=True)
def live_ready(app_configs, **kwargs):
    out = []
    for ch in ("email", "sms", "whatsapp", "push"):
        name = str(getattr(settings, f"COMMS_{ch.upper()}_PROVIDER", "")).lower()
        if name == "console":
            out.append(Warning(f"{ch} messages only go to the console (COMMS_{ch.upper()}_PROVIDER=console).",
                               hint="Set a real provider in .env before going live.", id=f"communications.W00{len(out) + 1}"))
    if "console" in getattr(settings, "EMAIL_BACKEND", ""):
        out.append(Warning("EMAIL_BACKEND is the console backend; no e-mail leaves the server.",
                           hint="Use SMTP or a transactional e-mail service with a verified domain.",
                           id="communications.W010"))
    if not getattr(settings, "COMMS_WEBHOOK_TOKEN", ""):
        out.append(Warning("COMMS_WEBHOOK_TOKEN is empty, so SMS/e-mail status callbacks are refused.",
                           id="communications.W011"))
    return out

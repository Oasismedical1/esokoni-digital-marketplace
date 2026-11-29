"""Turns an event + context into the words for one channel.

Order: an active MessageTemplate edited by staff -> the built-in files in
communications/templates/ -> a plain fallback. Missing placeholders become empty
instead of breaking the message."""
import string

from django.conf import settings
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string, select_template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from ..models import MessageTemplate

# event -> base name of the built-in files
FILE_FOR = {"welcome": "welcome", "verify_email": "code", "verify_phone": "code", "password_reset": "code",
            "staff_2fa": "code"}
SMS_FILE_FOR = {"verify_phone": "code", "verify_email": "code", "password_reset": "password_reset", "staff_2fa": "code"}


class _Safe(dict):
    def __missing__(self, key):
        return ""


def fill(text, ctx, html=False):
    values = _Safe({k: (escape(v) if html else v) for k, v in ctx.items() if not isinstance(v, (list, dict))})
    try:
        return string.Formatter().vformat(text or "", (), values)
    except (ValueError, IndexError, AttributeError):
        return text or ""


def site_url():
    return (getattr(settings, "ESOKONI_SITE_URL", "") or "http://localhost:3000").rstrip("/")


def absolute(link):
    link = str(link or "")
    if not link or link.startswith(("http://", "https://")):
        return link
    return site_url() + "/" + link.lstrip("/")


def _custom(event, channel, language):
    qs = MessageTemplate.objects.filter(event=event, channel=channel, is_active=True)
    return qs.filter(language=language).first() or qs.filter(language="en").first()


def render(event, channel, ctx, language="en"):
    ctx = dict(ctx)
    ctx.setdefault("site", site_url())
    ctx.setdefault("url", absolute(ctx.get("link")))
    tpl = _custom(event, channel, language)
    if channel == "email":
        return _email(event, ctx, tpl)
    if channel == "sms":
        if tpl and tpl.body:
            text = fill(tpl.body, ctx)
        else:
            name = SMS_FILE_FOR.get(event, "notification")
            text = render_to_string(f"sms/{name}.txt", ctx).strip()
        return {"text": " ".join(text.split())[:459]}
    if channel == "whatsapp":
        return _whatsapp(event, ctx, tpl, language)
    if channel == "push":
        title = fill(tpl.subject, ctx) if tpl and tpl.subject else ctx.get("title", "ESOKONI")
        body = fill(tpl.body, ctx) if tpl and tpl.body else ctx.get("body", "")
        return {"subject": str(title)[:100], "text": " ".join(str(body).split())[:240]}
    return {"subject": ctx.get("title", ""), "text": ctx.get("body", "")}


def _email(event, ctx, tpl):
    subject = fill(tpl.subject, ctx) if tpl and tpl.subject else (ctx.get("subject") or ctx.get("title") or "ESOKONI")
    ctx["subject"] = subject
    ctx.setdefault("preheader", str(ctx.get("body", ""))[:120])
    if ctx.get("url") and "button_url" not in ctx:
        ctx["button_url"] = ctx["url"]
    if tpl and tpl.html:
        ctx["content_html"] = mark_safe(fill(tpl.html, ctx, html=True))
        html = render_to_string("email/base.html", ctx)
    else:
        name = FILE_FOR.get(event, "notification")
        html = select_template([f"email/{event}.html", f"email/{name}.html"]).render(ctx)
    if tpl and tpl.body:
        text = fill(tpl.body, ctx)
    else:
        name = FILE_FOR.get(event, "notification")
        try:
            text = select_template([f"email/{event}.txt", f"email/{name}.txt"]).render(ctx)
        except TemplateDoesNotExist:
            text = f"{ctx.get('title', '')}\n\n{ctx.get('body', '')}\n\n{ctx.get('url', '')}"
    return {"subject": f"ESOKONI: {subject}"[:200] if not subject.startswith("ESOKONI") else subject[:200],
            "text": text.strip() + "\n", "html": html}


def _whatsapp(event, ctx, tpl, language):
    from ..models import ProviderConfiguration
    cfg = ProviderConfiguration.objects.filter(channel="whatsapp").first()
    options = cfg.options if cfg else {}
    name = (tpl.whatsapp_template if tpl and tpl.whatsapp_template else
            (options.get("templates") or {}).get(event) or options.get("default_template") or
            getattr(settings, "WHATSAPP_DEFAULT_TEMPLATE", ""))
    keys = [k.strip() for k in ((tpl.whatsapp_params if tpl else "") or options.get("default_params") or "title,body")
            .split(",") if k.strip()]
    params = [" ".join(str(ctx.get(k, "")).split())[:300] for k in keys]
    lang = (tpl.language if tpl else "") or options.get("language") or getattr(settings, "WHATSAPP_TEMPLATE_LANGUAGE", "en")
    return {"template": name, "params": params, "language": lang,
            "text": f"{ctx.get('title', '')}: {ctx.get('body', '')}"[:300]}

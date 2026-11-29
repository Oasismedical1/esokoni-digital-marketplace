"""Flutterwave API v3 client (Standard checkout). Standard library only.

Settings (.env): FLUTTERWAVE_SECRET_KEY (test key first: FLWSECK_TEST-...),
FLUTTERWAVE_SECRET_HASH (the webhook "secret hash" you set in the Flutterwave dashboard),
FLUTTERWAVE_REDIRECT_URL (optional).
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

BASE = "https://api.flutterwave.com/v3"


class FlutterwaveError(Exception):
    pass


def is_configured():
    return bool(getattr(settings, "FLUTTERWAVE_SECRET_KEY", ""))


def _request(method, path, payload=None):
    """Single HTTP call. Tests replace this function."""
    if not is_configured():
        raise FlutterwaveError("Flutterwave is not set up. Add FLUTTERWAVE_SECRET_KEY to .env.")
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {settings.FLUTTERWAVE_SECRET_KEY}")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode() or "{}"
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace") if exc.fp else ""
        raise FlutterwaveError(f"Flutterwave HTTP {exc.code}: {body[:300]}")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise FlutterwaveError(f"Could not reach Flutterwave: {exc}")
    try:
        return json.loads(body)
    except ValueError:
        raise FlutterwaveError("Flutterwave returned something that is not JSON.")


def create_payment(*, tx_ref, amount, currency, description, redirect_url, customer):
    """Standard checkout: returns the hosted payment page link."""
    resp = _request("POST", "/payments", {
        "tx_ref": tx_ref,
        "amount": str(amount),
        "currency": currency,
        "redirect_url": redirect_url,
        "payment_options": "mobilemoneyuganda,card",
        "customer": customer,
        "customizations": {"title": "ESOKONI", "description": description[:100]},
    })
    link = (resp.get("data") or {}).get("link")
    if resp.get("status") != "success" or not link:
        raise FlutterwaveError(f"Payment request failed: {resp.get('message', '')}")
    return link


def verify_by_reference(tx_ref):
    resp = _request("GET", "/transactions/verify_by_reference?" + urllib.parse.urlencode({"tx_ref": tx_ref}))
    if resp.get("status") != "success":
        # Flutterwave answers 'error' when no payment exists yet for this reference
        return {"status": "pending", "message": resp.get("message", "")}
    return resp.get("data") or {}


def webhook_is_genuine(header_value):
    """Flutterwave sends the secret hash you configured in the 'verif-hash' header."""
    import hmac
    expected = getattr(settings, "FLUTTERWAVE_SECRET_HASH", "")
    return bool(expected) and hmac.compare_digest(str(header_value or ""), expected)

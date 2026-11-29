"""Pesapal API 3.0 client (sandbox first). Uses only the Python standard library.

Settings (.env):  PESAPAL_ENV=sandbox|live, PESAPAL_CONSUMER_KEY, PESAPAL_CONSUMER_SECRET,
PESAPAL_IPN_ID (from `python manage.py pesapal_register_ipn <url>`), PESAPAL_CALLBACK_URL.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)

BASES = {
    "sandbox": "https://cybqa.pesapal.com/pesapalv3",
    "live": "https://pay.pesapal.com/v3",
}
STATUS_CODES = {0: "invalid", 1: "completed", 2: "failed", 3: "reversed"}


class PesapalError(Exception):
    pass


def base_url():
    env = getattr(settings, "PESAPAL_ENV", "sandbox")
    return BASES.get(env, BASES["sandbox"])


def is_configured():
    return bool(getattr(settings, "PESAPAL_CONSUMER_KEY", "") and getattr(settings, "PESAPAL_CONSUMER_SECRET", ""))


def _request(method, path, payload=None, token=None):
    """Single HTTP call. Tests replace this function."""
    url = base_url() + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode() or "{}"
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace") if exc.fp else ""
        raise PesapalError(f"Pesapal HTTP {exc.code}: {body[:300]}")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise PesapalError(f"Could not reach Pesapal: {exc}")
    try:
        return json.loads(body)
    except ValueError:
        raise PesapalError("Pesapal returned something that is not JSON.")


def _check(resp, what):
    err = resp.get("error")
    if err and (not isinstance(err, dict) or any(err.values())):
        msg = err.get("message") if isinstance(err, dict) else str(err)
        raise PesapalError(f"{what} failed: {msg or err}")
    status = str(resp.get("status", "200"))
    if status not in ("200", "", "None"):
        raise PesapalError(f"{what} failed with status {status}: {resp.get('message', '')}")
    return resp


def get_token():
    key = f"pesapal-token-{getattr(settings, 'PESAPAL_ENV', 'sandbox')}"
    token = cache.get(key)
    if token:
        return token
    if not is_configured():
        raise PesapalError("Pesapal keys are not set. Add PESAPAL_CONSUMER_KEY and PESAPAL_CONSUMER_SECRET to .env.")
    resp = _check(_request("POST", "/api/Auth/RequestToken", {
        "consumer_key": settings.PESAPAL_CONSUMER_KEY,
        "consumer_secret": settings.PESAPAL_CONSUMER_SECRET,
    }), "Pesapal sign-in")
    token = resp.get("token")
    if not token:
        raise PesapalError("Pesapal did not return a token.")
    cache.set(key, token, 4 * 60)  # tokens last 5 minutes
    return token


def register_ipn(url, notification_type="POST"):
    resp = _check(_request("POST", "/api/URLSetup/RegisterIPN",
                           {"url": url, "ipn_notification_type": notification_type}, get_token()), "IPN registration")
    return resp


def submit_order(*, merchant_reference, amount, currency, description, callback_url, billing):
    ipn_id = getattr(settings, "PESAPAL_IPN_ID", "")
    if not ipn_id:
        raise PesapalError("PESAPAL_IPN_ID is not set. Run: python manage.py pesapal_register_ipn <your ipn url>")
    payload = {
        "id": merchant_reference,
        "currency": currency,
        "amount": float(amount),
        "description": description[:100],
        "callback_url": callback_url,
        "notification_id": ipn_id,
        "billing_address": billing,
    }
    resp = _check(_request("POST", "/api/Transactions/SubmitOrderRequest", payload, get_token()), "Payment request")
    if not resp.get("order_tracking_id") or not resp.get("redirect_url"):
        raise PesapalError("Pesapal did not return a payment page.")
    return resp


def get_status(order_tracking_id):
    resp = _request("GET", f"/api/Transactions/GetTransactionStatus?orderTrackingId={order_tracking_id}",
                    None, get_token())
    # this endpoint reports failed payments in its fields, so don't treat them as call errors
    if str(resp.get("status", "200")) not in ("200", ""):
        raise PesapalError(f"Status check failed: {resp.get('message', '')}")
    return resp

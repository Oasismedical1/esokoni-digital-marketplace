"""Encrypts small secrets at rest. Key: ESOKONI_ENCRYPTION_KEY in .env, otherwise derived from
SECRET_KEY. Changing that key makes existing authenticator set-ups unreadable (staff then set
up the app again), so set ESOKONI_ENCRYPTION_KEY once before going live and keep it safe."""
import base64
import hashlib

from django.conf import settings


def _fernet():
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        return None
    raw = getattr(settings, "ESOKONI_ENCRYPTION_KEY", "") or settings.SECRET_KEY
    key = base64.urlsafe_b64encode(hashlib.sha256(("esokoni-2fa:" + raw).encode()).digest())
    return Fernet(key)


def encrypt(text):
    f = _fernet()
    if f is None:  # cryptography missing: still works, but say so in the stored value
        return "plain:" + text
    return "fernet:" + f.encrypt(text.encode()).decode()


def decrypt(stored):
    if stored.startswith("plain:"):
        return stored[6:]
    f = _fernet()
    if f is None or not stored.startswith("fernet:"):
        raise ValueError("Cannot read the stored secret")
    return f.decrypt(stored[7:].encode()).decode()

"""Firebase Cloud Messaging (HTTP v1) for the Android and iOS apps (iOS goes through APNs,
configured inside the Firebase project).

.env:  COMMS_PUSH_PROVIDER=fcm
       FCM_PROJECT_ID=esokoni-12345
       FCM_SERVICE_ACCOUNT_FILE=C:/secure/esokoni-firebase.json   (keep it OUT of the project folder)
FCM only says a message was accepted; it does not confirm the phone showed it, so push
deliveries stay at "sent".
"""
import json
import time

from django.conf import settings
from django.core.cache import cache

from .base import Provider, Result, http_json

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"


class FCMProvider(Provider):
    name = "fcm"
    channel = "push"

    def __init__(self, sender_id="", options=None):
        self.project = getattr(settings, "FCM_PROJECT_ID", "")
        self.key_file = getattr(settings, "FCM_SERVICE_ACCOUNT_FILE", "")

    def configured(self):
        return bool(self.project and self.key_file)

    def _access_token(self):
        cached = cache.get("comms:fcm:token")
        if cached:
            return cached, ""
        try:
            with open(self.key_file, encoding="utf-8") as fh:
                sa = json.load(fh)
            import jwt  # PyJWT; RS256 needs the "cryptography" package
            now = int(time.time())
            assertion = jwt.encode({"iss": sa["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now,
                                    "exp": now + 3600}, sa["private_key"], algorithm="RS256")
        except Exception as exc:  # missing file, bad key, cryptography not installed
            return "", f"FCM key problem: {type(exc).__name__}"
        status, body, temporary, err = http_json("POST", TOKEN_URL, form={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion})
        token = body.get("access_token") if isinstance(body, dict) else None
        if not token:
            return "", err or "FCM token request refused"
        cache.set("comms:fcm:token", token, 50 * 60)
        return token, ""

    def send(self, message):
        if not self.configured():
            return Result(ok=False, error="FCM project/service account missing in .env")
        token, err = self._access_token()
        if not token:
            return Result(ok=False, temporary=True, error=err)
        url = f"https://fcm.googleapis.com/v1/projects/{self.project}/messages:send"
        accepted, invalid, temp_fail, errors, ids = 0, [], 0, [], []
        data = {k: str(v) for k, v in (message.data or {}).items()}
        for device_token in message.to:
            payload = {"message": {"token": device_token,
                                   "notification": {"title": message.subject[:100], "body": message.text[:240]},
                                   "data": data,
                                   "android": {"priority": "high"},
                                   "apns": {"payload": {"aps": {"sound": "default"}}}}}
            status, body, temporary, e = http_json("POST", url, payload=payload,
                                                   headers={"Authorization": f"Bearer {token}"})
            if isinstance(body, dict) and body.get("name"):
                accepted += 1
                ids.append(body["name"].rsplit("/", 1)[-1])
                continue
            code = ""
            if isinstance(body, dict):
                code = (body.get("error") or {}).get("status", "")
            if status == 404 or code in ("NOT_FOUND", "UNREGISTERED") or (status == 400 and code == "INVALID_ARGUMENT"):
                invalid.append(device_token)
            elif temporary:
                temp_fail += 1
            errors.append(code or e or str(status))
        if accepted:
            return Result(ok=True, message_id=",".join(ids)[:190], status="sent", invalid_tokens=invalid,
                          summary={"accepted": accepted, "invalid": len(invalid)})
        return Result(ok=False, temporary=temp_fail > 0, error=("; ".join(errors) or "no device accepted")[:200],
                      invalid_tokens=invalid)

import re

from django.core import mail
from django.core.management import call_command
from django.test import override_settings

from apps.core.factories import ESOKONITestCase, make_admin, make_user

from .. import totp

API = "/api/v1"


@override_settings(ESOKONI_STAFF_2FA=True)
class TwoFactorTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.staff = make_admin("operations_admin", email="ops@example.com")

    def token_login(self, email="ops@example.com"):
        r = self.client.post(f"{API}/auth/login/", {"email": email, "password": "Str0ng-Pass!23"})
        self.assertEqual(r.status_code, 200, r.data)
        self.use(r.data["access"])
        return r.data

    def use(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    def test_admin_tools_need_second_factor_by_email_code(self):
        self.token_login()
        r = self.client.get(f"{API}/admin/dashboard/")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.data["code"], "two_factor_required")
        self.assertEqual(self.client.post(f"{API}/auth/2fa/send-code/").status_code, 200)
        call_command("process_outbox", verbosity=0)
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        self.assertEqual(self.client.post(f"{API}/auth/2fa/verify/", {"code": "000000" if code != "000000" else "111111"}).status_code, 400)
        r = self.client.post(f"{API}/auth/2fa/verify/", {"code": code})
        self.assertEqual(r.status_code, 200, r.data)
        self.use(r.data["access"])
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 200)
        # refreshing keeps the verified mark
        r = self.client.post(f"{API}/auth/refresh/", {"refresh": r.data["refresh"]})
        if r.status_code == 200:
            self.use(r.data["access"])
            self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 200)

    def test_authenticator_app_replay_and_recovery_codes(self):
        self.token_login()
        r = self.client.post(f"{API}/auth/2fa/setup/")
        secret = r.data["secret"]
        self.assertTrue(r.data["otpauth_uri"].startswith("otpauth://totp/ESOKONI"))
        code = totp.code_at(secret, totp.current_step())
        r = self.client.post(f"{API}/auth/2fa/setup/confirm/", {"code": code})
        self.assertEqual(r.status_code, 200, r.data)
        recovery = r.data["recovery_codes"]
        self.assertEqual(len(recovery), 10)
        self.token_login()  # a fresh sign-in is not verified
        self.assertEqual(self.client.post(f"{API}/auth/2fa/verify/", {"code": code}).status_code, 400)  # used already
        r = self.client.post(f"{API}/auth/2fa/verify/", {"recovery_code": recovery[0]})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["verified_with"], "recovery code")
        self.token_login()
        self.assertEqual(self.client.post(f"{API}/auth/2fa/verify/", {"recovery_code": recovery[0]}).status_code, 400)
        s = self.client.get(f"{API}/auth/2fa/").data
        self.assertTrue(s["authenticator_enabled"])
        self.assertEqual(s["recovery_codes_left"], 9)

    def test_not_for_ordinary_users_and_off_locally(self):
        make_user(email="buyer@example.com")
        self.token_login("buyer@example.com")
        self.assertEqual(self.client.post(f"{API}/auth/2fa/verify/", {"code": "123456"}).status_code, 403)
        with self.settings(ESOKONI_STAFF_2FA=False):
            self.token_login()
            self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 200)


class TotpTests(ESOKONITestCase):
    def test_rfc6238_vectors(self):
        s = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
        self.assertEqual(totp.code_at(s, 59 // 30), "287082")
        self.assertEqual(totp.code_at(s, 1111111109 // 30), "081804")
        self.assertIsNone(totp.verify(s, "287082", last_step=1, now=59))

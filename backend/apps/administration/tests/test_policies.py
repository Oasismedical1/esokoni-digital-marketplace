from django.core.management import CommandError, call_command

from apps.core.factories import ESOKONITestCase

from ..models import PolicyDocument

API = "/api/v1"


class SeedPoliciesTests(ESOKONITestCase):
    def test_drafts_then_publish(self):
        call_command("seed_policies", verbosity=0)
        self.assertEqual(PolicyDocument.objects.filter(version="1.0").count(), 9)
        self.assertFalse(PolicyDocument.objects.filter(is_current=True).exists())
        self.assertEqual(self.client.get(f"{API}/policies/terms/").status_code, 404)
        with self.assertRaises(CommandError):  # company details missing
            call_command("seed_policies", "--publish", verbosity=0)
        call_command("seed_policies", "--publish", "--company", "Teso Digital Technologies Ltd", "--email",
                     "support@esokoni.com", "--phone", "+256700000000", "--address", "Soroti City", verbosity=0)
        r = self.client.get(f"{API}/policies/privacy/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Teso Digital Technologies Ltd", r.data["content"])
        self.assertNotIn("to be added]", r.data["content"])
        call_command("seed_policies", "--publish", "--company", "X", "--email", "x@x.com", "--phone", "1",
                     "--address", "Y", verbosity=0)  # safe to repeat, never overwrites a published one
        self.assertEqual(PolicyDocument.objects.filter(kind="terms").count(), 1)
        self.assertIn("Teso Digital", PolicyDocument.objects.get(kind="terms").content)

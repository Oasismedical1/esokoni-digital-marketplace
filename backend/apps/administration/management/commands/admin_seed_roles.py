from django.core.management.base import BaseCommand

from apps.administration.models import AdminRole
from apps.administration.permissions import DEFAULT_ROLES


class Command(BaseCommand):
    help = ("Create the default administrator roles (never overwrites roles you have edited). "
            "--update adds permissions introduced by later stages to the built-in roles (never removes any).")

    def add_arguments(self, parser):
        parser.add_argument("--update", action="store_true")

    def handle(self, *args, **options):
        made = added = 0
        for code, (name, perms) in DEFAULT_ROLES.items():
            role, created = AdminRole.objects.get_or_create(code=code, defaults={"name": name, "permissions": perms,
                                                                                  "is_system": True})
            made += created
            if options["update"] and not created and role.is_system:
                missing = [p for p in perms if p not in (role.permissions or [])]
                if missing:
                    role.permissions = list(role.permissions or []) + missing
                    role.save(update_fields=["permissions"])
                    added += len(missing)
        msg = f"Created {made} role(s)."
        if options["update"]:
            msg += f" Added {added} new permission(s) to built-in roles."
        self.stdout.write(self.style.SUCCESS(msg + " Give roles at /api/v1/admin/staff/ or in Django admin."))

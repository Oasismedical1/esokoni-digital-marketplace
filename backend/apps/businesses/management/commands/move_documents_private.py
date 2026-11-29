"""One-off: move verification documents uploaded before the security update from
the public media folder into the private folder."""
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.businesses.models import BusinessDocument


class Command(BaseCommand):
    help = "Move old business documents from MEDIA_ROOT to PRIVATE_MEDIA_ROOT."

    def handle(self, *args, **options):
        public = Path(settings.MEDIA_ROOT)
        private = Path(settings.PRIVATE_MEDIA_ROOT)
        moved = missing = already = 0
        for doc in BusinessDocument.objects.all():
            name = doc.file.name
            if not name:
                continue
            dst = private / name
            if dst.exists():
                already += 1
                continue
            src = public / name
            if not src.exists():
                missing += 1
                self.stdout.write(self.style.WARNING(f"Missing: {name} (document {doc.pk})"))
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            if not doc.original_name:
                doc.original_name = src.name
                doc.save(update_fields=["original_name"])
            moved += 1
        self.stdout.write(self.style.SUCCESS(f"Moved: {moved}. Already private: {already}. Missing: {missing}."))

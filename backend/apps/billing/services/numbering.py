from django.db import transaction
from django.utils import timezone

from ..models import Counter


def next_number(name, prefix):
    """INV-2026-000001 style numbers, never repeated (row lock on the counter)."""
    year = timezone.localdate().year
    with transaction.atomic():
        c, _ = Counter.objects.select_for_update().get_or_create(name=name, year=year)
        c.value += 1
        c.save(update_fields=["value"])
    return f"{prefix}-{year}-{c.value:06d}"

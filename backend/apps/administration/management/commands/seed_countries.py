from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.locations.models import Country, District, Region

REGIONS = {
    "Central": ["Kampala", "Wakiso", "Mukono", "Masaka", "Entebbe"],
    "Eastern": ["Jinja", "Mbale", "Soroti"],
    "Northern": ["Gulu", "Lira", "Arua"],
    "Western": ["Mbarara", "Fort Portal", "Hoima"],
}


class Command(BaseCommand):
    help = "Create Uganda and its four regions, and place the seeded districts in them (safe to re-run)."

    def handle(self, *args, **options):
        ug, _ = Country.objects.get_or_create(code="UG", defaults={"name": "Uganda", "currency": "UGX", "phone_prefix": "256"})
        placed = 0
        for name, districts in REGIONS.items():
            region, _ = Region.objects.get_or_create(country=ug, slug=slugify(name), defaults={"name": name})
            for d in districts:
                placed += District.objects.filter(name__iexact=d, region__isnull=True).update(region=region)
        left = District.objects.filter(region__isnull=True).count()
        if not District.objects.exists():
            self.stdout.write("No districts yet - run: python manage.py seed_uganda, then this command again.")
        elif left:
            self.stdout.write(f"{left} district(s) still without a region.")
        self.stdout.write(self.style.SUCCESS(f"Uganda ready. Districts placed in regions: {placed}. "
                                             "Assign other districts in admin (Locations > Districts)."))

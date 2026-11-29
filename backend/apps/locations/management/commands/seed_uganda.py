from django.core.management.base import BaseCommand
from django.utils.text import slugify
from apps.locations.models import District, Town

# Kampala divisions + major districts - add more anytime in admin
DATA = {
    "Kampala": ["Central", "Kawempe", "Makindye", "Nakawa", "Rubaga"],
    "Wakiso": ["Entebbe", "Kira", "Nansana", "Kajjansi", "Kasangati", "Matugga"],
    "Mukono": ["Mukono Town", "Lugazi", "Seeta", "Nakifuma"],
    "Jinja": ["Jinja City", "Bugembe", "Kakira"],
    "Mbarara": ["Mbarara City", "Nyamitanga", "Kakoba"],
    "Gulu": ["Gulu City", "Laroo", "Pece"],
    "Lira": ["Lira City", "Ojwina"],
    "Mbale": ["Mbale City", "Nkoma"],
    "Masaka": ["Masaka City", "Kimaanya"],
    "Arua": ["Arua City", "Oli"],
    "Fort Portal": ["Fort Portal City", "Kijura"],
    "Hoima": ["Hoima City", "Busiisi"],
    "Soroti": ["Soroti City", "Arapai"],
    "Entebbe": ["Entebbe Town", "Kitooro", "Nkumba"],
}

class Command(BaseCommand):
    help = "Seed Uganda districts and towns"
    def handle(self, *args, **options):
        for d_name, towns in DATA.items():
            d, _ = District.objects.get_or_create(name=d_name, defaults={"slug": slugify(d_name)})
            for t_name in towns:
                Town.objects.get_or_create(district=d, slug=slugify(t_name), defaults={"name": t_name})
        self.stdout.write(self.style.SUCCESS("Uganda locations seeded. Run: python manage.py seed_uganda"))

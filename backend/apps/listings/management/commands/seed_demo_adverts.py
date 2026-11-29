"""python manage.py seed_demo_adverts            (adds ~16 sample adverts so the website has something to show)
   python manage.py seed_demo_adverts --remove   (deletes them again - do this before going live)

Every demo advert belongs to the account demo-seller@esokoni.invalid (which cannot sign in) and
its description starts with "[DEMO]", so it is easy to recognise and remove."""
import io
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

DEMO_EMAIL = "demo-seller@esokoni.invalid"

# (category name, title, price UGX, district, listing type, condition, featured)
ADS = [
    ("Cars", "Toyota Premio 2015, clean, low mileage", 32000000, "Soroti", "sale", "used_good", True),
    ("Cars", "Toyota Harrier 2012 for sale", 58000000, "Kampala", "sale", "used_good", False),
    ("Motorcycles", "Bajaj Boxer 150 2022, very good condition", 4800000, "Mbale", "sale", "used_good", False),
    ("Land", "Half acre plot near Soroti town, titled", 30000000, "Soroti", "sale", "not_applicable", True),
    ("Land", "5 acres agricultural land in Serere", 25000000, "Serere", "sale", "not_applicable", False),
    ("Residential Houses", "3 bedroom house for rent in Gulu", 900000, "Gulu", "rent", "not_applicable", False),
    ("Rentals", "Self-contained double rooms, Lira city", 250000, "Lira", "rent", "not_applicable", False),
    ("Mobile Phones", "Samsung Galaxy A55, 256 GB, boxed", 1450000, "Kampala", "sale", "new", True),
    ("Mobile Phones", "Tecno Camon 30, 8 GB RAM", 780000, "Soroti", "sale", "like_new", False),
    ("Televisions", "Hisense 43 inch smart TV", 1100000, "Jinja", "sale", "new", False),
    ("Furniture", "Five seater wooden sofa set", 1800000, "Mbarara", "sale", "new", False),
    ("Livestock", "Ankole cows, 4 heifers", 6400000, "Mbarara", "sale", "not_applicable", False),
    ("Poultry", "Kuroiler chicks, 4 weeks old", 6500, "Soroti", "sale", "not_applicable", True),
    ("Farm Produce", "Fresh cassava chips, 2 tonnes", 2600000, "Kumi", "sale", "not_applicable", False),
    ("Farm Equipment", "Tractor for hire, ploughing per acre", 120000, "Soroti", "hire", "used_good", False),
    ("Repairs", "Phone and laptop repairs, same day", 0, "Soroti", "service", "not_applicable", False),
]

COLOURS = [(10, 18, 80), (0, 122, 78), (201, 162, 74), (26, 36, 115), (0, 96, 61)]


def picture(text, colour):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1200, 900), colour)
    d = ImageDraw.Draw(img)
    for i in range(0, 900, 6):  # soft diagonal stripes
        d.line([(0, i), (i, 0)], fill=tuple(min(255, c + 12) for c in colour), width=2)
    words, lines, line = text.split(), [], ""
    for w in words:
        if len(line) + len(w) > 22:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    y = 380 - 40 * len(lines)
    for ln in lines[:4]:
        d.text((80, y), ln, fill=(255, 255, 255))
        y += 80
    d.text((80, 820), "ESOKONI demo advert", fill=(230, 230, 230))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Add (or --remove) sample adverts for testing the website."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        from apps.categories.models import Category
        from apps.listings.models import Listing, ListingImage
        from apps.locations.models import District
        User = get_user_model()
        if opts["remove"]:
            u = User.objects.filter(email=DEMO_EMAIL).first()
            n = 0
            if u:
                for l in Listing.objects.filter(seller=u):
                    for ph in l.photos.all():
                        ph.image.delete(save=False)
                    l.delete()
                    n += 1
            self.stdout.write(self.style.SUCCESS(f"Removed {n} demo advert(s)."))
            return
        if not Category.objects.exists():
            raise CommandError("No categories yet. Run: python manage.py seed_categories")
        if not District.objects.exists():
            raise CommandError("No districts yet. Run: python manage.py seed_uganda")
        seller, created = User.objects.get_or_create(email=DEMO_EMAIL, defaults={
            "first_name": "Demo", "last_name": "Seller", "phone_number": "0700000000"})
        if created:
            seller.set_unusable_password()
            seller.save()
        if Listing.objects.filter(seller=seller).exists():
            self.stdout.write("Demo adverts already exist. Use --remove first to make them again.")
            return
        made = 0
        for i, (cat_name, title, price, district, ltype, cond, featured) in enumerate(ADS):
            cat = Category.objects.filter(name__iexact=cat_name).first()
            if cat is None:
                continue
            d = District.objects.filter(name__iexact=district).first()
            l = Listing(seller=seller, category=cat, title=title, listing_type=ltype, condition=cond,
                        description=f"[DEMO] {title}. This is a sample advert for testing the ESOKONI website.",
                        district=d, status="published", is_featured=featured)
            if ltype == "service" and not price:
                l.price_type = "contact"
            else:
                l.price = price
                l.negotiable = True
                l.price_type = "negotiable"
            l.save()
            Listing.objects.filter(pk=l.pk).update(published_at=timezone.now() - timedelta(hours=random.randint(1, 240)),
                                                  views_count=random.randint(3, 400))
            ph = ListingImage(listing=l, is_primary=True)
            ph.image.save(f"demo-{l.public_reference}.jpg", ContentFile(picture(title, COLOURS[i % len(COLOURS)])), save=True)
            made += 1
        self.stdout.write(self.style.SUCCESS(f"Added {made} demo adverts. Remove them before launch: "
                                             "python manage.py seed_demo_adverts --remove"))

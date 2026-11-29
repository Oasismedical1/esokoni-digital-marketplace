"""python manage.py seed_categories

Creates the ESOKONI category tree from the Stage 9 plan, with the most useful details
(make, model, year ... for cars; size, tenure ... for land). Safe to run again: it only adds
what is missing and never changes categories or details staff have edited."""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.categories.models import Category, CategoryField

SALE, RENT, LEASE, HIRE, SERVICE, OPP = "sale", "rent", "lease", "hire", "service", "opportunity"

# (name, icon, listing types, details, children)
# detail: (label, type, choices/unit, filterable)
YEAR = ("Year", "number", "", True)
COND_NOTE = None

TREE = [
    ("Property", "building-2", [SALE, RENT, LEASE], [], [
        ("Land", "map", [SALE, LEASE], [
            ("Size", "measurement", "acres", True),
            ("Tenure", "choice", "Freehold\nMailo\nLeasehold\nCustomary", True),
            ("Land use", "choice", "Residential\nCommercial\nAgricultural\nIndustrial\nMixed", True),
            ("Title available", "boolean", "", True),
        ], []),
        ("Residential Houses", "house", [SALE, RENT], [
            ("Bedrooms", "number", "", True), ("Bathrooms", "number", "", True),
            ("Furnished", "boolean", "", True), ("Plot size", "measurement", "decimals", False),
        ], []),
        ("Apartments", "building", [SALE, RENT], [
            ("Bedrooms", "number", "", True), ("Bathrooms", "number", "", True), ("Furnished", "boolean", "", True),
        ], []),
        ("Rentals", "key-round", [RENT], [
            ("Rental type", "choice", "Single room\nDouble room\nSelf-contained\nHostel\nShop\nOffice\nWarehouse", True),
            ("Payment period", "choice", "Monthly\nQuarterly\nYearly", True),
        ], []),
        ("Commercial Property", "store", [SALE, RENT, LEASE], [
            ("Property type", "choice", "Shop\nOffice\nWarehouse\nHotel\nPlaza\nOther", True),
            ("Floor area", "measurement", "square metres", False),
        ], []),
    ]),
    ("Vehicles & Transport", "car", [SALE, HIRE], [], [
        ("Cars", "car", [SALE, HIRE], [
            ("Make", "choice", "Toyota\nNissan\nHonda\nMitsubishi\nSubaru\nMazda\nIsuzu\nMercedes-Benz\nBMW\nVolkswagen\nSuzuki\nFord\nHyundai\nKia\nOther", True),
            ("Model", "text", "", False), YEAR,
            ("Transmission", "choice", "Automatic\nManual", True),
            ("Fuel", "choice", "Petrol\nDiesel\nHybrid\nElectric", True),
            ("Mileage", "measurement", "km", False),
        ], []),
        ("Motorcycles", "bike", [SALE], [
            ("Make", "choice", "Bajaj\nTVS\nHonda\nYamaha\nSuzuki\nHaojue\nOther", True), YEAR,
            ("Engine size", "measurement", "cc", False),
        ], []),
        ("Trucks", "truck", [SALE, HIRE], [
            ("Make", "choice", "Isuzu\nMitsubishi Fuso\nHino\nTata\nMercedes-Benz\nScania\nOther", True), YEAR,
            ("Load capacity", "measurement", "tonnes", True),
        ], []),
        ("Buses", "bus", [SALE, HIRE], [("Seats", "number", "", True), YEAR], []),
        ("Spare Parts", "cog", [SALE], [("Fits make", "text", "", True)], []),
        ("Vehicle Accessories", "gauge", [SALE], [], []),
    ]),
    ("Electronics", "smartphone", [SALE], [], [
        ("Mobile Phones", "smartphone", [SALE], [
            ("Brand", "choice", "Samsung\nTecno\nInfinix\niPhone\nItel\nXiaomi\nOppo\nHuawei\nNokia\nOther", True),
            ("Model", "text", "", False),
            ("Storage", "choice", "16 GB\n32 GB\n64 GB\n128 GB\n256 GB\n512 GB\n1 TB", True),
            ("RAM", "choice", "1 GB\n2 GB\n3 GB\n4 GB\n6 GB\n8 GB\n12 GB+", True),
        ], []),
        ("Computers", "laptop", [SALE], [
            ("Type", "choice", "Laptop\nDesktop\nTablet\nServer", True),
            ("Brand", "choice", "HP\nDell\nLenovo\nApple\nAcer\nAsus\nOther", True),
            ("RAM", "choice", "4 GB\n8 GB\n16 GB\n32 GB+", True),
        ], []),
        ("Televisions", "tv", [SALE], [
            ("Brand", "choice", "Samsung\nLG\nHisense\nTCL\nSony\nOther", True), ("Screen size", "measurement", "inches", True),
            ("Smart TV", "boolean", "", True),
        ], []),
        ("Cameras", "camera", [SALE, HIRE], [], []),
        ("Electronics Accessories", "headphones", [SALE], [], []),
    ]),
    ("Home & Living", "sofa", [SALE], [], [
        ("Furniture", "sofa", [SALE], [("Material", "choice", "Wood\nMetal\nPlastic\nGlass\nFabric", True)], []),
        ("Household Appliances", "refrigerator", [SALE], [], []),
        ("Kitchen Equipment", "cooking-pot", [SALE], [], []),
        ("Home Decor", "lamp", [SALE], [], []),
    ]),
    ("Fashion & Beauty", "shirt", [SALE], [], [
        ("Clothing", "shirt", [SALE], [("For", "choice", "Men\nWomen\nChildren\nUnisex", True)], []),
        ("Shoes", "footprints", [SALE], [("For", "choice", "Men\nWomen\nChildren\nUnisex", True), ("Size", "text", "", True)], []),
        ("Bags", "shopping-bag", [SALE], [], []),
        ("Beauty Products", "sparkles", [SALE], [], []),
    ]),
    ("Agriculture & Livestock", "sprout", [SALE, HIRE], [], [
        ("Livestock", "beef", [SALE], [
            ("Animal", "choice", "Cattle\nGoats\nSheep\nPigs\nRabbits\nOther", True),
            ("Breed", "text", "", True), ("Number of animals", "number", "", True),
        ], []),
        ("Poultry", "egg", [SALE], [
            ("Bird", "choice", "Layers\nBroilers\nKienyeji (local)\nKuroiler\nDucks\nTurkeys\nOther", True),
            ("Age", "measurement", "weeks", False),
        ], []),
        ("Farm Produce", "wheat", [SALE], [
            ("Produce", "choice", "Maize\nBeans\nCassava\nGroundnuts\nSorghum\nMillet\nRice\nSimsim\nFruit\nVegetables\nFish\nOther", True),
            ("Quantity", "measurement", "kg", False),
        ], []),
        ("Seeds", "sprout", [SALE], [], []),
        ("Farm Equipment", "tractor", [SALE, HIRE], [], []),
        ("Agricultural Inputs", "flask-conical", [SALE], [
            ("Input type", "choice", "Fertiliser\nPesticide\nHerbicide\nAnimal feed\nVeterinary drugs\nOther", True),
        ], []),
    ]),
    ("Machinery & Equipment", "wrench", [SALE, HIRE], [], []),
    ("Building & Construction", "hard-hat", [SALE, HIRE, SERVICE], [], []),
    ("Business Opportunities", "briefcase", [OPP, SALE], [], []),
    ("Services", "handshake", [SERVICE], [], [
        ("Professional Services", "briefcase-business", [SERVICE], [], []),
        ("Transport Services", "truck", [SERVICE, HIRE], [], []),
        ("Repairs", "hammer", [SERVICE], [], []),
        ("Other Services", "circle-ellipsis", [SERVICE], [], []),
    ]),
]


class Command(BaseCommand):
    help = "Create the ESOKONI category tree (adds only what is missing)."

    @transaction.atomic
    def handle(self, *args, **options):
        made = fields = 0

        def add(node, parent, order):
            nonlocal made, fields
            name, icon, types, details, children = node
            cat = Category.objects.filter(name__iexact=name, parent=parent).first()
            if cat is None:
                cat = Category.objects.create(name=name, parent=parent, icon=icon, allowed_listing_types=types,
                                              sort_order=order)
                made += 1
            for i, (label, ftype, extra, filterable) in enumerate(details):
                key = label.lower().replace(" ", "_")
                if CategoryField.objects.filter(category=cat, key=key).exists():
                    continue
                kw = {"category": cat, "label": label, "key": key, "field_type": ftype, "sort_order": i * 10,
                      "is_filterable": filterable}
                if ftype in ("choice", "multichoice"):
                    kw["choices"] = extra
                elif ftype == "measurement":
                    kw["unit"] = extra
                CategoryField.objects.create(**kw)
                fields += 1
            for j, child in enumerate(children):
                add(child, cat, j * 10)

        for i, node in enumerate(TREE):
            add(node, None, i * 10)
        self.stdout.write(self.style.SUCCESS(
            f"Categories added: {made}. Details added: {fields}. Edit them at /api/v1/admin/categories/ or in Django admin."))

# fix_stage5b_1.py - check the business's CURRENT status (from the database)
# before an ad is submitted, approved or renewed.
# Run from the folder with manage.py:  python fix_stage5b_1.py
from pathlib import Path

p = Path(__file__).resolve().parent / "apps" / "listings" / "services.py"
t = p.read_text(encoding="utf-8")
old = """def _check_business(listing):
    from apps.businesses.services import business_can_advertise
    if listing.business_id and not business_can_advertise(listing.business):"""
new = """def _check_business(listing):
    from apps.businesses.models import Business
    from apps.businesses.services import business_can_advertise
    if not listing.business_id:
        return
    # read the business fresh from the database: a copy held in memory may be out of date
    business = Business.objects.filter(pk=listing.business_id).first()
    if not business_can_advertise(business):"""
if new in t:
    print("SKIP: already fixed")
elif old in t:
    p.write_text(t.replace(old, new, 1), encoding="utf-8")
    print("OK: apps/listings/services.py")
else:
    print("NOT FOUND - send me apps/listings/services.py")

# fix_stage5_1.py - lets anyone (not only signed-in users) see a business's live ads.
# Run from the folder with manage.py:  python fix_stage5_1.py
from pathlib import Path

p = Path(__file__).resolve().parent / "apps" / "businesses" / "views.py"
t = p.read_text(encoding="utf-8")
old = "if self.action in ['list','retrieve']: return [AllowAny()]"
new = "if self.action in ['list','retrieve','listings']: return [AllowAny()]"
if new in t:
    print("SKIP: already fixed")
elif old in t:
    p.write_text(t.replace(old, new, 1), encoding="utf-8")
    print("OK: apps/businesses/views.py - business listings are now public")
else:
    print("NOT FOUND - send me apps/businesses/views.py")

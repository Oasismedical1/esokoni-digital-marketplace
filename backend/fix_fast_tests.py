# fix_fast_tests.py - makes "python manage.py test" much faster.
# Real passwords use a deliberately slow hash (about 0.3 s each). Tests create
# hundreds of users, so during tests only we switch to a fast hash.
# Run from the folder with manage.py:  python fix_fast_tests.py
from pathlib import Path

p = Path(__file__).resolve().parent / "config" / "settings.py"
t = p.read_text(encoding="utf-8")
marker = "# --- Fast tests ---"
if marker in t:
    print("SKIP: already added")
else:
    t = t.rstrip() + '''

# --- Fast tests ---
import sys as _sys
if len(_sys.argv) > 1 and _sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests only, never live
# --- end fast tests ---
'''
    p.write_text(t, encoding="utf-8")
    print("OK: config/settings.py - fast password hashing during tests")

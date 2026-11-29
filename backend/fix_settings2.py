import re
from pathlib import Path
p = Path("config/settings.py")
t = p.read_text(encoding="utf-8")

correct = """INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "rest_framework_simplejwt.token_blacklist",
    "apps.core",
    "apps.accounts",
    "apps.categories",
    "apps.listings",
    "apps.locations",
    "apps.businesses",
]"""

# Replace whatever broken INSTALLED_APPS block exists, up to the closing ]
t2 = re.sub(r"INSTALLED_APPS\s*=\s*\[.*?\]", correct, t, count=1, flags=re.DOTALL)

if t2 == t:
    print("NOT FOUND - paste first 20 lines of settings.py")
else:
    p.write_text(t2, encoding="utf-8")
    print("FIXED OK")
    print(p.read_text(encoding="utf-8")[:1200])
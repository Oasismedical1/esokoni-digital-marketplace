from pathlib import Path
p = Path("config/settings.py")
t = p.read_text(encoding="utf-8")
# fix broken line
t = t.replace('"apps.locations\',', "'apps.locations',")
t = t.replace("apps.locations',\n    'apps.businesses", "apps.locations',")
# ensure businesses is there cleanly once
if "'apps.businesses'" not in t:
    t = t.replace("'apps.locations',", "'apps.locations',\n    'apps.businesses',")
p.write_text(t, encoding="utf-8")
print("FIXED")
print(p.read_text(encoding="utf-8").split("INSTALLED_APPS")[1][:500])
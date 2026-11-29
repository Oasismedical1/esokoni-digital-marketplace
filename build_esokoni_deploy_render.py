"""ESOKONI - deploy kit for Render + Cloudflare (esokoni.com) + Brevo e-mail + Cloudflare R2 photos.

Run ONCE from the project folder (the one with manage.py and the frontend folder):

    cd C:\\PROJECTS\\esokoni
    python build_esokoni_deploy_render.py

Safe to run again: anything already done is reported as SAME and left alone.

What it does
  Backend (Django)
    - config/settings.py   adds a "deploy" block: DATABASE_URL, WhiteNoise for admin styles,
                           photos on Cloudflare R2, HTTPS and cookie security, logging to Render.
                           Nothing changes on your computer until those settings are given.
    - requirements.txt     adds gunicorn, whitenoise, django-storages[s3]
    - apps/core/storage.py private documents (IDs, licences) go to a PRIVATE R2 bucket when set
  Frontend (Next.js)
    - next.config.ts       allows photos from media.esokoni.com
    - api/backend proxy    passes the visitor's real address (Cloudflare) to Django
  Project
    - render.yaml          one Blueprint: API, website, database, three scheduled jobs
    - DEPLOY.md            step-by-step: Render, Cloudflare DNS, R2, Brevo, first commands
    - .gitignore           makes sure .env, media and backups never reach GitHub

Secrets are NEVER written into any file. You type them into Render's dashboard.
"""
import datetime
import os
import shutil
import subprocess
import sys

def _is_backend(d):
    return os.path.exists(os.path.join(d, "manage.py")) and os.path.isdir(os.path.join(d, "config"))


def _find_frontend(d):
    for name in ("frontend", "web", "esokoni-frontend"):
        p = os.path.join(d, name)
        if os.path.exists(os.path.join(p, "next.config.ts")):
            return p
    return None


# Works from the project folder (C:\\PROJECTS\\esokoni), the backend folder or the frontend folder,
# with Django either in the project folder itself or in a "backend" folder beside "frontend".
BACKEND = FRONTEND = ROOT = None
for _start in (os.path.abspath(os.getcwd()), os.path.dirname(os.path.abspath(__file__))):
    for d in (_start, os.path.dirname(_start)):
        fe = _find_frontend(d)
        be = d if _is_backend(d) else (os.path.join(d, "backend") if _is_backend(os.path.join(d, "backend")) else None)
        if fe and be:
            ROOT, FRONTEND, BACKEND = d, fe, be
            break
    if ROOT:
        break
if not ROOT:
    sys.exit("Could not find the ESOKONI folders. Put this file in C:\\PROJECTS\\esokoni and run it there.")

FRONTEND_DIR = os.path.relpath(FRONTEND, ROOT).replace(os.sep, "/")
BACKEND_DIR = os.path.relpath(BACKEND, ROOT).replace(os.sep, "/")   # "." or "backend"
if BACKEND_DIR == ".":
    PY_PLACE = f"""    buildFilter:
      ignoredPaths:
        - {FRONTEND_DIR}/**
"""
    CD_BACKEND = ""
else:
    PY_PLACE = f"""    rootDir: {BACKEND_DIR}
"""
    CD_BACKEND = f"cd {BACKEND_DIR}"

STAMP = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP = os.path.join(ROOT, f"_backup_deploy_{STAMP}")
counts = {"OK": 0, "UPDATED": 0, "SAME": 0, "WARNING": 0}


def say(tag, msg):
    counts[tag] = counts.get(tag, 0) + 1
    print(f"  [{tag:7}] {msg}")


def rel(path):
    return os.path.relpath(path, ROOT)


def backup(path):
    if os.path.exists(path):
        dest = os.path.join(BACKUP, rel(path))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not os.path.exists(dest):
            shutil.copy2(path, dest)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def save(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def write(path, text):
    if os.path.exists(path):
        if read(path) == text:
            say("SAME", rel(path))
            return
        backup(path)
        save(path, text)
        say("UPDATED", rel(path))
    else:
        save(path, text)
        say("OK", rel(path))


def patch(path, pairs, label):
    """pairs = [(old, new)]; each applied once. Already applied -> SAME."""
    if not os.path.exists(path):
        say("WARNING", f"{rel(path)} not found - skipped ({label})")
        return
    text = read(path)
    changed = False
    for old, new in pairs:
        if new in text:
            continue
        if old in text:
            text = text.replace(old, new, 1)
            changed = True
        else:
            say("WARNING", f"{rel(path)}: could not find the expected code for {label}. Change it by hand (see DEPLOY.md).")
            return
    if changed:
        backup(path)
        save(path, text)
        say("UPDATED", f"{rel(path)} ({label})")
    else:
        say("SAME", f"{rel(path)} ({label})")


def append_block(path, marker, block, label):
    if not os.path.exists(path):
        say("WARNING", f"{rel(path)} not found - skipped ({label})")
        return
    text = read(path)
    if marker in text:
        start = text.index(marker)
        end_marker = "# --- end ESOKONI deploy ---"
        end = text.find(end_marker, start)
        if end != -1:
            end += len(end_marker)
            current = text[start:end]
            if current.strip() == block.strip():
                say("SAME", f"{rel(path)} ({label})")
                return
            backup(path)
            save(path, text[:start] + block.strip() + text[end:])
            say("UPDATED", f"{rel(path)} ({label})")
            return
    backup(path)
    save(path, text.rstrip() + "\n\n" + block.strip() + "\n")
    say("UPDATED", f"{rel(path)} ({label})")


def add_lines(path, lines, label):
    text = read(path) if os.path.exists(path) else ""
    have = {l.strip().lower() for l in text.splitlines()}
    missing = [l for l in lines if l.strip() and l.strip().lower() not in have]
    if not missing:
        say("SAME", f"{rel(path)} ({label})")
        return
    backup(path)
    save(path, text.rstrip("\n") + ("\n" if text else "") + "\n".join(missing) + "\n")
    say("UPDATED" if text else "OK", f"{rel(path)} ({label}: +{len(missing)})")


# ---------------------------------------------------------------------------------------------
# 1. Django settings
# ---------------------------------------------------------------------------------------------
SETTINGS_BLOCK = r'''
# --- ESOKONI deploy (Render + Cloudflare R2 + Brevo) ---
# Everything here is switched on by settings typed into Render's dashboard.
# On your computer none of them are set, so development works exactly as before.
import importlib.util as _ilud
import os as _osd
import sys as _sysd
from urllib.parse import unquote as _unq, urlparse as _urlp
from django.core.exceptions import ImproperlyConfigured as _Improper

# Render gives every service an address like esokoni-api.onrender.com; allow it (health checks use it).
_render_host = _osd.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS = list(ALLOWED_HOSTS) + [_render_host]

# Database: Render provides one DATABASE_URL instead of DB_NAME / DB_USER / ...
_db_url = config("DATABASE_URL", default="")
if _db_url:
    _u = _urlp(_db_url)
    DATABASES["default"].update({
        "NAME": _unq(_u.path.lstrip("/")),
        "USER": _unq(_u.username or ""),
        "PASSWORD": _unq(_u.password or ""),
        "HOST": _u.hostname or "",
        "PORT": str(_u.port or 5432),
        "CONN_MAX_AGE": config("DB_CONN_MAX_AGE", default=60, cast=int),
        "CONN_HEALTH_CHECKS": True,
    })

# Files. Admin styles are served by WhiteNoise; photos and videos go to Cloudflare R2 when set.
_static_backend = "django.contrib.staticfiles.storage.StaticFilesStorage"
if _ilud.find_spec("whitenoise"):
    if "whitenoise.middleware.WhiteNoiseMiddleware" not in MIDDLEWARE:
        MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
                          "whitenoise.middleware.WhiteNoiseMiddleware")
    if not DEBUG:
        _static_backend = "whitenoise.storage.CompressedManifestStaticFilesStorage"

R2_ACCOUNT_ID = config("R2_ACCOUNT_ID", default="")
R2_BUCKET = config("R2_BUCKET", default="")                  # public bucket: advert photos, logos, videos
R2_PRIVATE_BUCKET = config("R2_PRIVATE_BUCKET", default="")  # private bucket: IDs, licences, evidence
R2_PUBLIC_DOMAIN = config("R2_PUBLIC_DOMAIN", default="")    # e.g. media.esokoni.com (connected to R2_BUCKET)
_r2_keys = config("R2_ACCESS_KEY_ID", default="") and config("R2_SECRET_ACCESS_KEY", default="")
R2_ENABLED = bool(R2_ACCOUNT_ID and R2_BUCKET and _r2_keys)
if not _r2_keys:
    R2_PRIVATE_BUCKET = ""

_media_backend = "django.core.files.storage.FileSystemStorage"
if R2_ENABLED:
    if not _ilud.find_spec("storages"):
        raise _Improper("R2 is set but django-storages is missing: pip install -r requirements.txt")
    if not R2_PUBLIC_DOMAIN:
        raise _Improper("Set R2_PUBLIC_DOMAIN (e.g. media.esokoni.com) so photos have a public address.")
    AWS_ACCESS_KEY_ID = config("R2_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = config("R2_SECRET_ACCESS_KEY")
    AWS_STORAGE_BUCKET_NAME = R2_BUCKET
    AWS_S3_ENDPOINT_URL = f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
    AWS_S3_REGION_NAME = "auto"
    AWS_S3_SIGNATURE_VERSION = "s3v4"
    AWS_S3_CUSTOM_DOMAIN = R2_PUBLIC_DOMAIN
    AWS_S3_URL_PROTOCOL = "https:"
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False      # public photos: plain, cacheable addresses
    AWS_S3_FILE_OVERWRITE = False     # never replace someone else's file with the same name
    AWS_S3_OBJECT_PARAMETERS = {"CacheControl": "public, max-age=2592000"}
    MEDIA_URL = f"https://{R2_PUBLIC_DOMAIN}/"
    _media_backend = "storages.backends.s3.S3Storage"
elif not DEBUG and not (len(_sysd.argv) > 1 and _sysd.argv[1] in ("test", "collectstatic")):
    print("WARNING: R2 is not set - uploaded photos are saved on the server's disk and are LOST on the "
          "next deploy. Set R2_ACCOUNT_ID, R2_BUCKET, R2_PUBLIC_DOMAIN and the R2 keys.", file=_sysd.stderr)

STORAGES = {"default": {"BACKEND": _media_backend}, "staticfiles": {"BACKEND": _static_backend}}

# Live-server security (DEBUG=False)
if not DEBUG:
    if SECRET_KEY.startswith("development-only"):
        raise _Improper("SECRET_KEY must be set on the live server.")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
    # Start at one hour; raise to 31536000 (a year) once everything works on https.
    SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=3600, cast=int)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = config("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False, cast=bool)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="https://api.esokoni.com", cast=Csv())
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"plain": {"format": "%(levelname)s %(name)s: %(message)s"}},
        "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
        "root": {"handlers": ["console"], "level": config("LOG_LEVEL", default="INFO")},
        "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
    }
# --- end ESOKONI deploy ---
'''

# ---------------------------------------------------------------------------------------------
# 2. Private documents on a private R2 bucket
# ---------------------------------------------------------------------------------------------
STORAGE_OLD = '''_private = PrivateFileStorage()


def private_storage():
    return _private
'''
STORAGE_NEW = '''_private = PrivateFileStorage()
_private_live = None


def private_storage():
    """Private R2 bucket on the live server (R2_PRIVATE_BUCKET), the private folder otherwise."""
    global _private_live
    bucket = getattr(settings, "R2_PRIVATE_BUCKET", "")
    if not bucket:
        return _private
    if _private_live is None:
        from storages.backends.s3 import S3Storage

        class PrivateR2Storage(S3Storage):
            def url(self, name, *args, **kwargs):
                raise ValueError("Private files have no public URL. Use the download endpoint.")

        _private_live = PrivateR2Storage(bucket_name=bucket, custom_domain=None, querystring_auth=True,
                                         default_acl=None, file_overwrite=False, object_parameters={})
    return _private_live
'''

# ---------------------------------------------------------------------------------------------
# 3. Frontend patches
# ---------------------------------------------------------------------------------------------
NEXT_OLD_1 = '''const api = new URL(process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000");
'''
NEXT_NEW_1 = '''const api = new URL(process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000");
// Live photos come from Cloudflare R2, e.g. NEXT_PUBLIC_MEDIA_URL=https://media.esokoni.com
const media = process.env.NEXT_PUBLIC_MEDIA_URL ? new URL(process.env.NEXT_PUBLIC_MEDIA_URL) : null;
'''
NEXT_OLD_2 = '''      { protocol: api.protocol.replace(":", "") as "http" | "https", hostname: api.hostname, port: api.port, pathname: "/media/**" },
    ],'''
NEXT_NEW_2 = '''      { protocol: api.protocol.replace(":", "") as "http" | "https", hostname: api.hostname, port: api.port, pathname: "/media/**" },
      ...(media ? [{ protocol: "https" as const, hostname: media.hostname, pathname: "/**" }] : []),
    ],'''

PROXY_OLD = '''  const ip = req.headers.get("x-forwarded-for") || req.headers.get("x-real-ip");'''
PROXY_NEW = '''  // Cloudflare puts the visitor's real address in cf-connecting-ip; use it first.
  const ip = req.headers.get("cf-connecting-ip") || req.headers.get("x-forwarded-for")?.split(",")[0].trim() || req.headers.get("x-real-ip");'''

# ---------------------------------------------------------------------------------------------
# 4. render.yaml
# ---------------------------------------------------------------------------------------------
RENDER_YAML = f'''# ESOKONI on Render - created by build_esokoni_deploy_render.py
# Render dashboard -> New -> Blueprint -> pick this GitHub repo.
# Region frankfurt is the closest Render region to Uganda.
# Secrets (e-mail, Pesapal, R2 keys...) are NOT here: add them to the "esokoni-shared"
# environment group in the dashboard (see DEPLOY.md, step 4).

envVarGroups:
  - name: esokoni-shared
    envVars:
      - key: PYTHON_VERSION
        value: "3.12.8"
      - key: DEBUG
        value: "False"
      - key: SECRET_KEY
        generateValue: true
      - key: ESOKONI_ENCRYPTION_KEY        # protects 2FA secrets. NEVER change it after going live.
        generateValue: true
      - key: ALLOWED_HOSTS
        value: api.esokoni.com
      - key: CORS_ALLOWED_ORIGINS
        value: https://esokoni.com,https://www.esokoni.com
      - key: CSRF_TRUSTED_ORIGINS
        value: https://api.esokoni.com,https://esokoni.com,https://www.esokoni.com
      - key: ESOKONI_SITE_URL
        value: https://esokoni.com
      - key: ESOKONI_STAFF_2FA
        value: "True"
      - key: ESOKONI_AUTO_APPROVE
        value: "False"
      # Messages are sent straight away; the 15-minute job retries any that failed.
      - key: COMMS_DELIVERY_MODE
        value: inline
      # E-mail through Brevo (login and SMTP key go in the dashboard)
      - key: EMAIL_BACKEND
        value: django.core.mail.backends.smtp.EmailBackend
      - key: EMAIL_HOST
        value: smtp-relay.brevo.com
      - key: EMAIL_PORT
        value: "587"
      - key: EMAIL_USE_TLS
        value: "True"
      - key: DEFAULT_FROM_EMAIL
        value: ESOKONI <no-reply@esokoni.com>
      - key: ESOKONI_EMAIL_NOTIFICATIONS
        value: "True"
      - key: ESOKONI_SALES_EMAIL
        value: sales@esokoni.com
      # Payments stay in SANDBOX until Pesapal approves the merchant account.
      - key: PESAPAL_ENV
        value: sandbox
      # Photos on Cloudflare R2 (account id and keys go in the dashboard)
      - key: R2_BUCKET
        value: esokoni-media
      - key: R2_PRIVATE_BUCKET
        value: esokoni-private
      - key: R2_PUBLIC_DOMAIN
        value: media.esokoni.com
      - key: ESOKONI_CURRENCY
        value: UGX

databases:
  - name: esokoni-db
    databaseName: esokoni
    user: esokoni
    region: frankfurt
    plan: 0.1c-256mb               # Basic-256mb. Move up to 0.5c-1g (Basic-1gb) when traffic grows.
    postgresMajorVersion: "17"

services:
  # ---------------- Django API: https://api.esokoni.com ----------------
  - type: web
    name: esokoni-api
    runtime: python
    region: frankfurt
    plan: 0.5c-512mb               # Starter
{PY_PLACE}    buildCommand: pip install -r requirements.txt && python manage.py collectstatic --noinput
    preDeployCommand: python manage.py migrate --noinput
    startCommand: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
    healthCheckPath: /api/v1/health/
    domains:
      - api.esokoni.com
    envVars:
      - key: DATABASE_URL
        fromDatabase:
          name: esokoni-db
          property: connectionString
      - fromGroup: esokoni-shared

  # ---------------- Next.js website: https://esokoni.com ----------------
  - type: web
    name: esokoni-web
    runtime: node
    region: frankfurt
    plan: 0.5c-512mb               # Starter
    rootDir: {FRONTEND_DIR}
    buildCommand: npm install --no-audit --no-fund && npm run build
    startCommand: npm run start
    healthCheckPath: /robots.txt
    domains:
      - esokoni.com
      - www.esokoni.com
    envVars:
      - key: NODE_VERSION
        value: "22"
      - key: API_URL
        value: https://api.esokoni.com
      - key: NEXT_PUBLIC_API_URL
        value: https://api.esokoni.com
      - key: NEXT_PUBLIC_SITE_URL
        value: https://esokoni.com
      - key: NEXT_PUBLIC_APP_URL
        value: https://esokoni.com
      - key: NEXT_PUBLIC_MEDIA_URL
        value: https://media.esokoni.com
      - key: NEXT_PUBLIC_CURRENCY
        value: UGX
      - key: NEXT_TELEMETRY_DISABLED
        value: "1"

  # ---------------- Scheduled jobs (times are UTC; Kampala = UTC+3) ----------------
  - type: cron
    name: esokoni-outbox
    runtime: python
    region: frankfurt
    schedule: "*/15 * * * *"        # retry e-mails/SMS that failed
{PY_PLACE}    buildCommand: pip install -r requirements.txt
    startCommand: python manage.py process_outbox
    envVars:
      - key: DATABASE_URL
        fromDatabase:
          name: esokoni-db
          property: connectionString
      - fromGroup: esokoni-shared

  - type: cron
    name: esokoni-hourly
    runtime: python
    region: frankfurt
    schedule: "7 * * * *"           # saved-search alerts
{PY_PLACE}    buildCommand: pip install -r requirements.txt
    startCommand: python manage.py send_saved_search_alerts
    envVars:
      - key: DATABASE_URL
        fromDatabase:
          name: esokoni-db
          property: connectionString
      - fromGroup: esokoni-shared

  - type: cron
    name: esokoni-daily
    runtime: python
    region: frankfurt
    schedule: "5 0 * * *"           # 03:05 Kampala time
{PY_PLACE}    buildCommand: pip install -r requirements.txt
    startCommand: python manage.py expire_listings && python manage.py admin_daily && python manage.py billing_daily && python manage.py promotion_reminders
    envVars:
      - key: DATABASE_URL
        fromDatabase:
          name: esokoni-db
          property: connectionString
      - fromGroup: esokoni-shared
'''

# ---------------------------------------------------------------------------------------------
# 5. DEPLOY.md
# ---------------------------------------------------------------------------------------------
_cd = (CD_BACKEND + "\n   ") if CD_BACKEND else ""
_back = "\n   cd .." if CD_BACKEND else ""
STEP0_CMDS = (f"   {_cd}pip install -r requirements.txt\n   python manage.py check\n"
              f"   python manage.py test apps --keepdb{_back}\n   cd {FRONTEND_DIR}\n   npm run build\n   cd ..\n")
DEPLOY_MD = f'''# Deploying ESOKONI

Render (API, website, database, jobs) + Cloudflare (esokoni.com DNS, R2 photos) + Brevo (e-mail).

| Address | What | Render service |
|---|---|---|
| https://esokoni.com (and www) | the website | esokoni-web |
| https://api.esokoni.com | Django API and admin | esokoni-api |
| https://media.esokoni.com | photos and videos | Cloudflare R2 bucket `esokoni-media` |

**Expected monthly cost to start:** 2 web services on Starter ($7 each) + Postgres Basic-256mb ($6)
+ 3 scheduled jobs (about $1 each minimum) = **about $23-30**. R2 and Brevo start free.
Check Render's pricing page before you subscribe; prices change.

> **Never upload `.env` to GitHub.** All secrets go into Render's dashboard only.
> **Payments stay in sandbox** (`PESAPAL_ENV=sandbox`) until Pesapal approves the merchant account.

---

## Step 0 - Before anything (on your computer)

1. GitHub repository is **private**.
2. `.env` is not tracked. In the project folder:
   ```
   git rm --cached .env
   git status
   ```
   `git status` must NOT list `.env`. (The old database password that was exposed must be changed:
   you will use a brand-new Render database anyway.)
3. The frontend has no `.git` folder of its own (one repository for everything), and
   `{FRONTEND_DIR}/package-lock.json` is committed.
4. Install the new packages and check nothing broke:
   ```
{STEP0_CMDS}   ```
5. Commit and push:
   ```
   git add -A
   git commit -m "Deploy kit for Render"
   git push
   ```

## Step 1 - Cloudflare R2 (photos)

1. Cloudflare dashboard -> **R2 Object Storage** -> enable it (free tier: 10 GB stored, free downloads).
2. Create bucket **esokoni-media** (photos, logos, videos - public).
3. Create bucket **esokoni-private** (IDs, licences, evidence - stays private, no public access).
4. Open **esokoni-media** -> Settings -> **Custom Domains** -> Connect domain -> `media.esokoni.com`.
   Do NOT connect any domain or public URL to esokoni-private.
5. R2 -> **Manage API tokens** -> Create token: *Object Read & Write*, limited to the two buckets.
   Copy the **Access Key ID**, **Secret Access Key** and your **Account ID** (shown on the R2 page).
   Keep them for step 4.

## Step 2 - Brevo (e-mail)

1. Sign up at brevo.com (free plan: 300 e-mails a day).
2. **Senders, Domains & Dedicated IPs -> Domains -> Add a domain** -> `esokoni.com`.
   Brevo shows DNS records (a `brevo-code` TXT, DKIM records, and a DMARC TXT).
   Add each one in Cloudflare -> esokoni.com -> **DNS** -> Add record, with the proxy **off (grey cloud)**.
   Click *Authenticate* in Brevo when done. This keeps ESOKONI e-mails out of spam.
3. Add sender `no-reply@esokoni.com` (name: ESOKONI).
4. **SMTP & API -> SMTP** tab -> *Generate a new SMTP key*. Copy the **Login** (looks like
   `xxxx@smtp-brevo.com`) and the **SMTP key**. Keep them for step 4.

## Step 3 - Render Blueprint

1. Sign up at render.com with GitHub and allow access to the ESOKONI repository.
2. Add a payment card (Starter services are paid; the free tier sleeps and loses uploads).
3. **New -> Blueprint** -> pick the repository. Render reads `render.yaml` and shows:
   esokoni-db, esokoni-api, esokoni-web, esokoni-outbox, esokoni-hourly, esokoni-daily, and the
   environment group esokoni-shared. Click **Apply**.
4. The first deploy of esokoni-api runs `migrate` automatically. Wait until both web services are *Live*.
   They work at their `.onrender.com` addresses before the domain is connected.

## Step 4 - Secrets (Render dashboard -> Environment Groups -> esokoni-shared)

Add these keys (Add Environment Variable), then **Save**. Every service using the group restarts.

| Key | Value |
|---|---|
| EMAIL_HOST_USER | Brevo SMTP login |
| EMAIL_HOST_PASSWORD | Brevo SMTP key |
| R2_ACCOUNT_ID | Cloudflare account id |
| R2_ACCESS_KEY_ID | R2 token access key |
| R2_SECRET_ACCESS_KEY | R2 token secret |
| PESAPAL_CONSUMER_KEY | Pesapal **sandbox** key |
| PESAPAL_CONSUMER_SECRET | Pesapal **sandbox** secret |
| PESAPAL_IPN_ID | from step 6 |
| MTN_MOMO_MERCHANT_CODE | MTN merchant code |
| AIRTEL_MERCHANT_CODE | Airtel merchant code |
| ESOKONI_LEGAL_NAME | Teso Digital Technologies Ltd (as registered) |
| ESOKONI_TIN | URA TIN |
| AT_USERNAME / AT_API_KEY / AT_SENDER_ID / COMMS_SMS_PROVIDER=africastalking | only when SMS is ready |
| FLUTTERWAVE_* | only if you use Flutterwave (TEST keys first) |

Until the R2 keys are set, uploads are saved on the server's disk and **lost at the next deploy** -
so set R2 before anyone posts adverts.

## Step 5 - Connect esokoni.com (Cloudflare DNS)

1. Render -> esokoni-web -> **Settings -> Custom Domains**: esokoni.com and www.esokoni.com are listed
   (from render.yaml). Render -> esokoni-api: api.esokoni.com. Each shows the target, e.g.
   `esokoni-web.onrender.com` (copy the exact names from Render).
2. Cloudflare -> esokoni.com -> **DNS -> Records**:

   | Type | Name | Target | Proxy |
   |---|---|---|---|
   | CNAME | `@` | esokoni-web.onrender.com | DNS only first |
   | CNAME | `www` | esokoni-web.onrender.com | DNS only first |
   | CNAME | `api` | esokoni-api.onrender.com | DNS only first |
   (`media` was added by R2 in step 1.)

3. Back in Render click **Verify** on each domain and wait for the certificate (*Certificate issued*).
4. Then in Cloudflare you may turn the proxy on (orange cloud) for `@`, `www` and `api`.
5. Cloudflare -> **SSL/TLS -> Overview -> Full (strict)**. Never "Flexible" (causes endless redirects).
6. Cloudflare -> **Security -> Bots**: keep *Bot Fight Mode* OFF - the website's server talks to
   api.esokoni.com and must not be challenged. Use Security rules for real attacks instead.

## Step 6 - First commands (Render -> esokoni-api -> **Shell**)

```
python manage.py createsuperuser
python manage.py seed_countries
python manage.py seed_uganda
python manage.py admin_seed_roles
python manage.py billing_seed
python manage.py billing_apply_strategy            # shows the new prices (dry run)
python manage.py billing_apply_strategy --apply    # applies them
python manage.py seed_pages
python manage.py pesapal_register_ipn https://api.esokoni.com/api/v1/billing/pesapal/ipn/
python manage.py comms_test --channel email --to you@example.com   # check e-mail works
```
Copy the printed `PESAPAL_IPN_ID` into esokoni-shared (step 4).

**Categories from your computer.** On your computer, in the folder with manage.py:
```
python manage.py dumpdata categories --indent 2 -o categories.json
```
Render -> esokoni-db -> **Connect -> External** - copy the External Database URL. Then, in the same
PowerShell window (it is only used for this window, never saved):
```
$env:DATABASE_URL = "postgresql://...external url..."
python manage.py loaddata categories.json
Remove-Item Env:DATABASE_URL
```
Delete `categories.json` afterwards (do not commit it).

Sign in at https://api.esokoni.com/admin/ - staff must set up two-factor sign-in (it is required live).

## Step 7 - Check

- https://esokoni.com opens; adverts list; https://api.esokoni.com/api/v1/health/ answers.
- Register a test account: the verification e-mail arrives (check spam the first time).
- Post a test advert with a photo: the photo address starts with https://media.esokoni.com/.
- Pay a test invoice with Pesapal **sandbox**: the package activates only after Django confirms it
  with Pesapal (never from the browser redirect).
- Render -> each cron job -> *Trigger Run* once and read the logs.
- Delete the test advert and account.

## Going live with payments (only after Pesapal approval)

1. In esokoni-shared set `PESAPAL_ENV=live` and the **live** key and secret.
2. Run `pesapal_register_ipn` again (live) and replace `PESAPAL_IPN_ID`.
3. Make one small real payment and confirm it on the real statement.
4. MTN/Airtel merchant-code payments: staff confirm each one against the real statement before
   approving.

## Day to day

- **Deploy:** push to GitHub; Render builds and deploys automatically (migrations run first).
- **Logs:** Render -> service -> Logs.
- **Backups:** Render keeps daily database backups on paid plans; also download one monthly:
  Render -> esokoni-db -> Backups (or `pg_dump` with the external URL).
- **Upgrade path when ESOKONI grows:** database 0.5c-1g (Basic-1gb, about $19), API to 1c-2g (Standard,
  about $25), then more instances. Raise `SECURE_HSTS_SECONDS` to 31536000 once https is stable.
'''

GITIGNORE_LINES = [
    "# --- ESOKONI deploy ---",
    ".env",
    ".env.local",
    ".env.production",
    ".env.*.local",
    "media/",
    "private_media/",
    "staticfiles/",
    "_backup_*/",
    "categories.json",
    "node_modules/",
    ".next/",
]


def main():
    print(f"\nESOKONI deploy kit -> {ROOT}")
    print(f"Backend folder:  {BACKEND}\nFrontend folder: {FRONTEND}\n")

    print("Backend")
    append_block(os.path.join(BACKEND, "config", "settings.py"),
                 "# --- ESOKONI deploy (Render + Cloudflare R2 + Brevo) ---", SETTINGS_BLOCK, "deploy settings")
    add_lines(os.path.join(BACKEND, "requirements.txt"),
              ["gunicorn>=23.0", "whitenoise>=6.8", "django-storages[s3]>=1.14.4"], "server packages")
    patch(os.path.join(BACKEND, "apps", "core", "storage.py"), [(STORAGE_OLD, STORAGE_NEW)], "private R2 bucket")

    print("\nFrontend")
    patch(os.path.join(FRONTEND, "next.config.ts"),
          [(NEXT_OLD_1, NEXT_NEW_1), (NEXT_OLD_2, NEXT_NEW_2)], "photos from media.esokoni.com")
    patch(os.path.join(FRONTEND, "src", "app", "api", "backend", "[...path]", "route.ts"),
          [(PROXY_OLD, PROXY_NEW)], "visitor address from Cloudflare")

    print("\nProject")
    write(os.path.join(ROOT, "render.yaml"), RENDER_YAML)
    write(os.path.join(ROOT, "DEPLOY.md"), DEPLOY_MD)
    add_lines(os.path.join(ROOT, ".gitignore"), GITIGNORE_LINES, "never upload secrets or uploads")

    # Safety check: .env must not be tracked by git
    try:
        out = subprocess.run(["git", "ls-files", ".env", "*.env", "*/.env", f"{FRONTEND_DIR}/.env*"], cwd=ROOT,
                             capture_output=True, text=True, timeout=20)
        tracked = [l for l in out.stdout.splitlines() if l.strip() and not l.endswith(".env.example")]
        if tracked:
            say("WARNING", "git still tracks: " + ", ".join(tracked) + "  -> run: git rm --cached " + " ".join(tracked))
        elif out.returncode == 0:
            print("  [CHECK  ] .env is not tracked by git - good")
    except (OSError, subprocess.SubprocessError):
        print("  [CHECK  ] git not available here - make sure `git status` never lists .env")

    print(f"\nDone: {counts['OK']} new, {counts['UPDATED']} updated, {counts['SAME']} unchanged, "
          f"{counts['WARNING']} warnings.")
    if os.path.isdir(BACKUP):
        print(f"Old copies saved in {rel(BACKUP)}")
    print("\nNext:")
    for line in STEP0_CMDS.splitlines():
        print("  " + line.strip())
    print("  then follow DEPLOY.md (step 0 onwards)\n")


if __name__ == "__main__":
    main()

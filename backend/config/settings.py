from pathlib import Path
from decouple import config, Csv
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = config("SECRET_KEY", default="development-only-change-me")
DEBUG = config("DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv())
INSTALLED_APPS = [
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
    "apps.notifications",
    "apps.inquiries",
    "apps.favourites",
    "apps.sellers",
    "apps.buyers",
    "apps.messaging",
    "apps.reports",
    "apps.marketplace",
    "apps.billing",
    "apps.administration",
]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "corsheaders.middleware.CorsMiddleware", "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware"]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True, "OPTIONS": {"context_processors": ["django.template.context_processors.debug", "django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": config("DB_NAME", default="esokoni"), "USER": config("DB_USER", default="postgres"), "PASSWORD": config("DB_PASSWORD", default=""), "HOST": config("DB_HOST", default="127.0.0.1"), "PORT": config("DB_PORT", default="5432")}}
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"}, {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"}, {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"}, {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"}]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Kampala"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", default="http://localhost:3000", cast=Csv())
AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

from datetime import timedelta
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "registration": "5/hour",
    "login": "10/minute",
}

# --- ESOKONI Stage 5 ---
REST_FRAMEWORK.setdefault("DEFAULT_THROTTLE_RATES", {}).update({
    "inquiry": "10/hour",
    "contact_reveal": "30/hour",
    "uploads": "120/hour",
})

# Listings
ESOKONI_LISTING_DAYS = config("ESOKONI_LISTING_DAYS", default=30, cast=int)
ESOKONI_AUTO_APPROVE = config("ESOKONI_AUTO_APPROVE", default=False, cast=bool)
ESOKONI_MIN_PHOTOS = 1
ESOKONI_MAX_PHOTOS_PER_LISTING = 10   # Stage 6 plans will set this per plan
ESOKONI_MAX_UPLOAD_MB = 8
ESOKONI_IMAGE_MAX_PX = 1600
ESOKONI_THUMB_MAX_PX = 400
ESOKONI_MAX_SAVED_SEARCHES = 20

# Uploads: allow a phone photo through, reject anything huge early
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Email: printed to the terminal until a real provider (e.g. Brevo) is set in .env
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="ESOKONI <no-reply@localhost>")
ESOKONI_EMAIL_NOTIFICATIONS = config("ESOKONI_EMAIL_NOTIFICATIONS", default=False, cast=bool)
# --- end Stage 5 ---

# --- ESOKONI Stage 5b ---
# Private files (business documents, IDs). NOT inside MEDIA_ROOT and never served
# publicly. On the live server this folder must be on a persistent disk.
PRIVATE_MEDIA_ROOT = config("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media"))
ESOKONI_MAX_DOCUMENT_MB = 10
# --- end Stage 5b ---

# --- Fast tests ---
import sys as _sys
if len(_sys.argv) > 1 and _sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests only, never live
# --- end fast tests ---

# --- ESOKONI buyer experience ---
REST_FRAMEWORK.setdefault("DEFAULT_THROTTLE_RATES", {}).update({"reports": "20/day"})
# Public address of the website, used in share links (e.g. https://esokoni.ug)
ESOKONI_SITE_URL = config("ESOKONI_SITE_URL", default="")
# --- end buyer experience ---

# --- ESOKONI Stage 6 billing ---
# Pesapal API 3.0. Sandbox first; switch PESAPAL_ENV to live only after Pesapal approves the merchant account.
PESAPAL_ENV = config("PESAPAL_ENV", default="sandbox")
PESAPAL_CONSUMER_KEY = config("PESAPAL_CONSUMER_KEY", default="")
PESAPAL_CONSUMER_SECRET = config("PESAPAL_CONSUMER_SECRET", default="")
PESAPAL_IPN_ID = config("PESAPAL_IPN_ID", default="")
PESAPAL_CALLBACK_URL = config("PESAPAL_CALLBACK_URL", default="")
# Flutterwave API v3 (use the TEST secret key first)
FLUTTERWAVE_SECRET_KEY = config("FLUTTERWAVE_SECRET_KEY", default="")
FLUTTERWAVE_SECRET_HASH = config("FLUTTERWAVE_SECRET_HASH", default="")  # webhook secret hash set in the dashboard
FLUTTERWAVE_REDIRECT_URL = config("FLUTTERWAVE_REDIRECT_URL", default="")
# MTN MoMo and Airtel Money merchant codes (customer pays, submits the transaction ID, staff confirm)
ESOKONI_MOMO_CODES = {
    "mtn": {"code": config("MTN_MOMO_MERCHANT_CODE", default=""),
            "name": config("MTN_MOMO_MERCHANT_NAME", default="ESOKONI"),
            "ussd": config("MTN_MOMO_USSD", default="*165*3#")},
    "airtel": {"code": config("AIRTEL_MERCHANT_CODE", default=""),
               "name": config("AIRTEL_MERCHANT_NAME", default="ESOKONI"),
               "ussd": config("AIRTEL_MERCHANT_USSD", default="*185*9#")},
}
ESOKONI_INVOICE_DUE_DAYS = 7
ESOKONI_RENEWAL_REMINDER_DAYS = [7, 3, 1]
# --- end Stage 6 billing ---

# --- ESOKONI Stage 7A administration ---
ESOKONI_VERIFICATION_VALID_DAYS = 730  # identity verification lasts 2 years
# --- end Stage 7A ---

# --- ESOKONI Stage 7B governance ---
import importlib.util as _ilu
INSTALLED_APPS += ["django.contrib.postgres"]
if "apps.core.middleware.MaintenanceModeMiddleware" not in MIDDLEWARE:
    MIDDLEWARE.insert(1, "apps.core.middleware.MaintenanceModeMiddleware")
# API documentation (OpenAPI / Swagger) - needs: pip install drf-spectacular
if _ilu.find_spec("drf_spectacular"):
    INSTALLED_APPS += ["drf_spectacular"]
    REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"] = "drf_spectacular.openapi.AutoSchema"
    SPECTACULAR_SETTINGS = {
        "TITLE": "ESOKONI API",
        "DESCRIPTION": "Marketplace API for the ESOKONI website and mobile app.",
        "VERSION": "1.0.0",
        "SERVE_INCLUDE_SCHEMA": False,
        # open while developing; staff-only on the live server
        "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny" if DEBUG else "rest_framework.permissions.IsAdminUser"],
    }
# --- end Stage 7B ---

# --- ESOKONI Stage 8 communications ---
import sys as _sys8
INSTALLED_APPS += ["apps.communications"]
# Providers: console (prints, for development) | a real provider | disabled.  Keys stay in .env.
COMMS_EMAIL_PROVIDER = config("COMMS_EMAIL_PROVIDER", default="django")        # uses EMAIL_BACKEND / EMAIL_HOST ...
COMMS_SMS_PROVIDER = config("COMMS_SMS_PROVIDER", default="console")           # africastalking
COMMS_WHATSAPP_PROVIDER = config("COMMS_WHATSAPP_PROVIDER", default="disabled")  # meta (optional channel)
COMMS_PUSH_PROVIDER = config("COMMS_PUSH_PROVIDER", default="console")         # fcm
COMMS_DELIVERY_MODE = config("COMMS_DELIVERY_MODE", default="auto")  # auto | celery | inline | queue
COMMS_WEBHOOK_TOKEN = config("COMMS_WEBHOOK_TOKEN", default="")      # secret in SMS/e-mail callback URLs
COMMS_HTTP_TIMEOUT = 20
for _name, _default, _cast in (("EMAIL_HOST", "", str), ("EMAIL_PORT", 587, int), ("EMAIL_HOST_USER", "", str),
                               ("EMAIL_HOST_PASSWORD", "", str), ("EMAIL_USE_TLS", True, bool),
                               ("EMAIL_TIMEOUT", 20, int)):
    if _name not in globals():  # keep anything already set above
        globals()[_name] = config(_name, default=_default, cast=_cast)
AT_USERNAME = config("AT_USERNAME", default="")
AT_API_KEY = config("AT_API_KEY", default="")
AT_SENDER_ID = config("AT_SENDER_ID", default="")
WHATSAPP_TOKEN = config("WHATSAPP_TOKEN", default="")
WHATSAPP_PHONE_NUMBER_ID = config("WHATSAPP_PHONE_NUMBER_ID", default="")
WHATSAPP_APP_SECRET = config("WHATSAPP_APP_SECRET", default="")
WHATSAPP_VERIFY_TOKEN = config("WHATSAPP_VERIFY_TOKEN", default="")
WHATSAPP_API_VERSION = config("WHATSAPP_API_VERSION", default="v21.0")
WHATSAPP_DEFAULT_TEMPLATE = config("WHATSAPP_DEFAULT_TEMPLATE", default="")
WHATSAPP_TEMPLATE_LANGUAGE = config("WHATSAPP_TEMPLATE_LANGUAGE", default="en")
FCM_PROJECT_ID = config("FCM_PROJECT_ID", default="")
FCM_SERVICE_ACCOUNT_FILE = config("FCM_SERVICE_ACCOUNT_FILE", default="")
ESOKONI_EXPIRY_REMINDER_DAYS = [7, 3]
REST_FRAMEWORK.setdefault("DEFAULT_THROTTLE_RATES", {}).update({"otp": "20/hour"})
# Background jobs: Celery + Redis (optional). Leave CELERY_BROKER_URL empty to use process_outbox instead.
CELERY_BROKER_URL = config("CELERY_BROKER_URL", default="")   # e.g. redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND = None
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BEAT_SCHEDULE = {
    "outbox-every-minute": {"task": "communications.process_outbox", "schedule": 60.0},
    "saved-search-alerts-hourly": {"task": "communications.saved_search_alerts", "schedule": 3600.0},
    "daily-jobs": {"task": "esokoni.daily_jobs", "schedule": 86400.0},
}
if len(_sys8.argv) > 1 and _sys8.argv[1] == "test":
    COMMS_DELIVERY_MODE = "queue"          # tests send explicitly; nothing leaves the machine
    COMMS_SMS_PROVIDER = COMMS_PUSH_PROVIDER = "console"
    COMMS_EMAIL_PROVIDER = "django"
    COMMS_WHATSAPP_PROVIDER = "disabled"
    CELERY_BROKER_URL = ""
# --- end Stage 8 ---

# --- ESOKONI Stage 8B final backend ---
import sys as _sys8b
INSTALLED_APPS += ["apps.security", "apps.content"]
# Staff must confirm sign-in with a second factor before using administration tools.
# On by default on a live server (DEBUG off); switch on locally with ESOKONI_STAFF_2FA=True to try it.
ESOKONI_STAFF_2FA = config("ESOKONI_STAFF_2FA", default=not DEBUG, cast=bool)
ESOKONI_2FA_MESSAGE_CODES = True    # allow codes by e-mail/SMS as well as the authenticator app
ESOKONI_2FA_SMS = True              # use SMS for those codes when the phone is verified
ESOKONI_ENCRYPTION_KEY = config("ESOKONI_ENCRYPTION_KEY", default="")  # set once before going live; never change
ESOKONI_MAX_VIDEOS = 1              # videos per advert
ESOKONI_MAX_VIDEO_MB = 50           # also raise the web server upload limit (nginx client_max_body_size)
if len(_sys8b.argv) > 1 and _sys8b.argv[1] == "test":
    ESOKONI_STAFF_2FA = False       # the two-factor tests switch it on themselves
# --- end Stage 8B ---

# --- ESOKONI Stage 8C insights ---
INSTALLED_APPS += ["apps.insights"]
ESOKONI_CURRENCY = "UGX"
ESOKONI_LEGAL_NAME = config("ESOKONI_LEGAL_NAME", default="ESOKONI")   # registered company name for receipts
ESOKONI_TIN = config("ESOKONI_TIN", default="")                         # URA TIN, printed on receipts when set
ESOKONI_VAT_RATE = config("ESOKONI_VAT_RATE", default=0, cast=float)    # 0 until VAT-registered; then 18 (prices include VAT)
ESOKONI_MONTHLY_COSTS = config("ESOKONI_MONTHLY_COSTS", default=8400000, cast=int)  # break-even line on the KPI page
ESOKONI_SALES_EMAIL = config("ESOKONI_SALES_EMAIL", default="")         # where "Advertise with us" requests are e-mailed
# --- end Stage 8C ---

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

# --- ESOKONI Stage 8D orders ---
INSTALLED_APPS += ["apps.orders"]
ESOKONI_ORDERS_PER_DAY = config("ESOKONI_ORDERS_PER_DAY", default=10, cast=int)            # per buyer, stops fake orders
ESOKONI_ORDER_AUTO_CANCEL_DAYS = config("ESOKONI_ORDER_AUTO_CANCEL_DAYS", default=3, cast=int)  # unanswered orders close
ESOKONI_ORDER_AUTO_COMPLETE_DAYS = config("ESOKONI_ORDER_AUTO_COMPLETE_DAYS", default=7, cast=int)  # handed over -> received
# --- end Stage 8D ---

# --- ESOKONI legal details ---
ESOKONI_ADDRESS = config("ESOKONI_ADDRESS", default="")              # physical address shown in the policies
ESOKONI_SUPPORT_EMAIL = config("ESOKONI_SUPPORT_EMAIL", default="")  # complaints and privacy requests
ESOKONI_SUPPORT_PHONE = config("ESOKONI_SUPPORT_PHONE", default="")
# --- end legal details ---

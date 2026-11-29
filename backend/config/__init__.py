# Celery app for background jobs (Stage 8); optional - the project runs without it.
try:
    from .celery import app as celery_app
except ImportError:
    celery_app = None

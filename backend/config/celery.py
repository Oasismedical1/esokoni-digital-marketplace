"""Celery for ESOKONI background jobs (Stage 8).

Start (with Redis running and CELERY_BROKER_URL set in .env):
    celery -A config worker -l info --pool=solo      (Windows needs --pool=solo)
    celery -A config beat -l info                    (the schedule: outbox, alerts, daily jobs)
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("esokoni")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

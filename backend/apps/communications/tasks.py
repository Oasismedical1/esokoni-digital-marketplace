"""Background jobs (8.6, 8.14). Work with Celery + Redis when installed and configured
(CELERY_BROKER_URL in .env); without Celery the same functions run from the
process_outbox command, so nothing here is required for development."""
import importlib.util
import logging

log = logging.getLogger("esokoni.communications")

if importlib.util.find_spec("celery"):
    from celery import shared_task
else:  # tiny stand-in so imports work without Celery
    class _Task:
        def __init__(self, fn):
            self.fn = fn
            self.__name__ = fn.__name__

        def __call__(self, *a, **kw):
            return self.fn(*a, **kw)

        def delay(self, *a, **kw):
            return self.fn(*a, **kw)

        def apply_async(self, args=(), kwargs=None, **_options):
            return None  # without a broker, process_outbox handles retries

    def shared_task(*dargs, **dkwargs):
        if dargs and callable(dargs[0]):
            return _Task(dargs[0])
        return lambda fn: _Task(fn)


@shared_task(name="communications.deliver", ignore_result=True, acks_late=True)
def deliver_delivery(delivery_id):
    from .services.delivery_service import deliver
    deliver(delivery_id)


@shared_task(name="communications.process_outbox", ignore_result=True)
def process_outbox():
    from .services.delivery_service import process_due
    return process_due()


@shared_task(name="communications.saved_search_alerts", ignore_result=True)
def saved_search_alerts():
    from apps.favourites.alerts import run_saved_search_alerts
    return run_saved_search_alerts()


@shared_task(name="esokoni.daily_jobs", ignore_result=True)
def daily_jobs():
    """All the once-a-day jobs in one place (also available as separate commands)."""
    from django.core.management import call_command
    for cmd in ("expire_listings", "admin_daily", "billing_daily"):
        try:
            call_command(cmd)
        except Exception:
            log.exception("Daily job %s failed", cmd)

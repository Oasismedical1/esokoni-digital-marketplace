from django.apps import AppConfig


class InsightsConfig(AppConfig):
    """Stage 8C: advert performance numbers sellers can see (and that justify paid promotion),
    banner reports for advertisers, and the management KPI dashboard."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.insights"
    verbose_name = "Insights and KPIs"

    def ready(self):
        from . import signals  # noqa: F401

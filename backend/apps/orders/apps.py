from django.apps import AppConfig


class OrdersConfig(AppConfig):
    """Stage 8D: buyers order online; each order lands in the seller's ESOKONI Messages as an
    order card and moves through accept -> ready -> delivered -> received. Payment is made to the
    seller on pickup or delivery (ESOKONI does not hold buyers' money)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.orders"
    verbose_name = "Orders"

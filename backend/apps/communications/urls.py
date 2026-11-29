"""Mounted at /api/v1/ (config/urls.py)."""
from django.urls import path

from . import admin_views, auth_views, views, webhooks

C = "communications/"
urlpatterns = [
    # notification centre
    path(C + "notifications/", views.notifications, name="comms-notifications"),
    path(C + "notifications/mark-read/", views.mark_read, name="comms-mark-read"),
    path(C + "notifications/mark-all-read/", views.mark_all_read, name="comms-mark-all-read"),
    path(C + "notifications/unread-count/", views.unread_count, name="comms-unread-count"),
    path(C + "notifications/archive/", views.archive, name="comms-archive"),
    path(C + "notifications/<int:pk>/", views.notification_detail, name="comms-notification"),
    # preferences and consent
    path(C + "preferences/", views.preference_view, name="comms-preferences"),
    path(C + "preferences/update/", views.preference_view, name="comms-preferences-update"),
    path(C + "consents/", views.consents, name="comms-consents"),
    path(C + "consents/withdraw/", views.withdraw_consent, name="comms-consents-withdraw"),
    # devices
    path(C + "devices/", views.devices, name="comms-devices"),
    path(C + "devices/register/", views.register_device, name="comms-device-register"),
    path(C + "devices/unregister/", views.unregister_device, name="comms-device-unregister"),
    # saved-search alerts
    path(C + "saved-search-alerts/", views.saved_search_alerts, name="comms-saved-search-alerts"),
    path(C + "saved-search-alerts/<int:pk>/", views.saved_search_alert_detail, name="comms-saved-search-alert"),
    # staff
    path(C + "admin/delivery-logs/", admin_views.delivery_logs, name="comms-admin-deliveries"),
    path(C + "admin/delivery-logs/<int:pk>/", admin_views.delivery_detail, name="comms-admin-delivery"),
    path(C + "admin/failed-deliveries/", admin_views.failed_deliveries, name="comms-admin-failed"),
    path(C + "admin/deliveries/<int:pk>/retry/", admin_views.retry_delivery, name="comms-admin-retry"),
    path(C + "admin/deliveries/<int:pk>/cancel/", admin_views.cancel_delivery, name="comms-admin-cancel"),
    path(C + "admin/provider-status/", admin_views.provider_status, name="comms-admin-provider-status"),
    path(C + "admin/providers/<str:channel>/", admin_views.provider_config, name="comms-admin-provider"),
    path(C + "admin/templates/", admin_views.templates, name="comms-admin-templates"),
    path(C + "admin/templates/preview/", admin_views.template_preview, name="comms-admin-template-preview"),
    path(C + "admin/templates/<int:pk>/", admin_views.template_detail, name="comms-admin-template"),
    path(C + "admin/consents/", admin_views.consent_records, name="comms-admin-consents"),
    path(C + "admin/message-logs/", admin_views.message_logs, name="comms-admin-message-logs"),
    path(C + "admin/analytics/", admin_views.analytics, name="comms-admin-analytics"),
    # provider callbacks
    path(C + "webhooks/sms/<str:provider>/", webhooks.sms_status, name="comms-webhook-sms"),
    path(C + "webhooks/email/", webhooks.email_status, name="comms-webhook-email"),
    path(C + "webhooks/whatsapp/", webhooks.whatsapp, name="comms-webhook-whatsapp"),
    # verification and password recovery (under /api/v1/auth/)
    path("auth/verify-email/request/", auth_views.verify_email_request, name="verify-email-request"),
    path("auth/verify-email/confirm/", auth_views.verify_email_confirm, name="verify-email-confirm"),
    path("auth/verify-phone/request/", auth_views.verify_phone_request, name="verify-phone-request"),
    path("auth/verify-phone/confirm/", auth_views.verify_phone_confirm, name="verify-phone-confirm"),
    path("auth/password-reset/request/", auth_views.password_reset_request, name="password-reset-request"),
    path("auth/password-reset/confirm/", auth_views.password_reset_confirm, name="password-reset-confirm"),
]

from django.urls import path

from . import views

urlpatterns = [
    path("auth/2fa/", views.status_view, name="2fa-status"),
    path("auth/2fa/setup/", views.setup, name="2fa-setup"),
    path("auth/2fa/setup/confirm/", views.setup_confirm, name="2fa-setup-confirm"),
    path("auth/2fa/send-code/", views.send_code, name="2fa-send-code"),
    path("auth/2fa/verify/", views.verify, name="2fa-verify"),
    path("auth/2fa/recovery-codes/", views.recovery_codes, name="2fa-recovery-codes"),
    path("auth/2fa/disable/", views.disable, name="2fa-disable"),
]

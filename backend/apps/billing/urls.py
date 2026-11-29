from django.urls import path

from . import views

urlpatterns = [
    path("billing/plans/", views.plans, name="billing-plans"),
    path("billing/promotion-types/", views.promotion_types, name="billing-promotion-types"),
    path("billing/subscription/", views.my_subscription, name="billing-subscription"),
    path("billing/subscribe/", views.subscribe, name="billing-subscribe"),
    path("billing/credits/", views.credits, name="billing-credits"),
    path("billing/promotions/", views.my_promotions, name="billing-promotions"),
    path("billing/invoices/", views.invoices, name="billing-invoices"),
    path("billing/invoices/<str:number>/", views.invoice_detail, name="billing-invoice"),
    path("billing/payment-methods/", views.payment_methods, name="billing-payment-methods"),
    path("billing/invoices/<str:number>/pay/", views.pay_invoice, name="billing-pay"),
    path("billing/invoices/<str:number>/submit-transaction/", views.submit_transaction, name="billing-submit-transaction"),
    path("billing/invoices/<str:number>/check/", views.check_payment, name="billing-check"),
    path("billing/invoices/<str:number>/cancel/", views.cancel_invoice, name="billing-cancel"),
    path("billing/receipts/<str:number>/print/", views.receipt_print, name="billing-receipt-print"),
    path("billing/pesapal/ipn/", views.pesapal_ipn, name="pesapal-ipn"),
    path("billing/pesapal/callback/", views.pesapal_callback, name="pesapal-callback"),
    path("billing/flutterwave/webhook/", views.flutterwave_webhook, name="flutterwave-webhook"),
    path("billing/flutterwave/callback/", views.flutterwave_callback, name="flutterwave-callback"),
    path("billing/admin/summary/", views.admin_summary, name="billing-admin-summary"),
    path("billing/admin/merchant-payments/", views.admin_pending_merchant_payments, name="billing-admin-merchant-payments"),
    path("billing/admin/payments/<str:reference>/confirm/", views.admin_confirm_merchant_payment, name="billing-admin-confirm"),
    path("billing/admin/payments/<str:reference>/reject/", views.admin_reject_merchant_payment, name="billing-admin-reject"),
    path("billing/admin/invoices/<str:number>/refund/", views.admin_refund, name="billing-admin-refund"),
    path("billing/admin/grant/", views.admin_grant, name="billing-admin-grant"),
]

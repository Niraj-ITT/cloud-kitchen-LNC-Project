from django.urls import path

from apps.payments.views import PaymentCallbackView, PayOrderView, RefundOrderView

urlpatterns = [
    path("orders/<int:order_id>/payments", PayOrderView.as_view(), name="order-pay"),
    path("payments/callback", PaymentCallbackView.as_view(), name="payment-callback"),
    path("orders/<int:order_id>/refund", RefundOrderView.as_view(), name="order-refund"),
]

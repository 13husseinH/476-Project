"""Proxy pattern for the (simulated) payment system. App code should only ever use PaymentProxy."""

from .payment_proxy import PaymentProxy
from .payment_service import PaymentError, PaymentService
from .real_payment_service import RealPaymentService

__all__ = ["PaymentService", "RealPaymentService", "PaymentProxy", "PaymentError"]

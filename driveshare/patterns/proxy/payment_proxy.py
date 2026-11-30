"""Proxy pattern: the protection proxy that stands in front of the real payment service."""

from ...db import get_db
from ...models import booking as booking_model
from .payment_service import PaymentError, PaymentService
from .real_payment_service import RealPaymentService


# "Proxy"
class PaymentProxy(PaymentService):
    """Like ProtectionProxy in the slides. That one holds the password and only
    calls RealClient if the user types it correctly. This one holds the logged-in
    user and only calls RealPaymentService if they're allowed to pay this booking."""

    def __init__(self, user):
        self._user = user
        # created lazily, like `if (rs == null) rs = new RealSubject()` in
        # the slides. A refused payment never even builds the real service.
        self._real = None

    def pay(self, booking_id):
        self._check_access(booking_id)
        if self._real is None:
            self._real = RealPaymentService()
        return self._real.pay(booking_id)

    def _check_access(self, booking_id):
        """Raise PaymentError with a friendly reason unless this user can pay this booking right now."""
        if self._user is None:
            raise PaymentError("Log in to pay.")

        booking = booking_model.get(booking_id)
        # someone else's booking gets the same message as a missing one, so
        # this can't be used to find out which booking ids exist
        if booking is None or booking["renter_id"] != self._user["id"]:
            raise PaymentError("Booking not found.")
        if booking["status"] != "confirmed":
            raise PaymentError("You can only pay once the owner confirms the booking.")
        if booking["payment_id"] is not None:
            raise PaymentError("This booking is already paid.")

        # read the balance fresh from the DB. The user row we were handed
        # might be from the start of the request.
        balance = get_db().execute(
            "SELECT balance_cents FROM users WHERE id = ?", (self._user["id"],)
        ).fetchone()[0]
        if balance < booking["total_cents"]:
            raise PaymentError("Not enough balance to pay for this trip.")

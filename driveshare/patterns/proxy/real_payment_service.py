"""Proxy pattern: the RealSubject. It actually moves the (pretend) money."""

import sqlite3

from ...db import get_db
from ...filters import money
from ...models import booking as booking_model
from ...models import notification
from ...timeutil import now_string
from .payment_service import PaymentError, PaymentService


# "RealSubject"
class RealPaymentService(PaymentService):
    """Like RealClient in the slides: it does the work and trusts whoever
    calls it. All the "should this be allowed?" checks live in PaymentProxy, so
    nothing outside the proxy should create this class."""

    def pay(self, booking_id):
        booking = booking_model.get(booking_id)
        amount = booking["total_cents"]
        db = get_db()
        try:
            # one transaction: take from the renter, give to the owner, record
            # the payment. Either all three happen or none of them do.
            with db:
                taken = db.execute(
                    "UPDATE users SET balance_cents = balance_cents - ? WHERE id = ? AND balance_cents >= ?",
                    (amount, booking["renter_id"], amount),
                )
                if taken.rowcount != 1:
                    # the proxy already checked this, but the balance could
                    # have changed in between. Raising rolls the transaction back.
                    raise PaymentError("Not enough balance to pay for this trip.")
                db.execute(
                    "UPDATE users SET balance_cents = balance_cents + ? WHERE id = ?",
                    (amount, booking["owner_id"]),
                )
                db.execute(
                    "INSERT INTO payments (booking_id, payer_id, payee_id, amount_cents, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (booking_id, booking["renter_id"], booking["owner_id"], amount, now_string()),
                )
        except sqlite3.IntegrityError as err:
            # UNIQUE(booking_id) tripped: a second Pay click got here first
            raise PaymentError("This booking is already paid.") from err

        car = f"{booking['year']} {booking['model']}"
        notification.add(booking["renter_id"], f"You paid {money(amount)} for the {car}.", "/bookings")
        notification.add(
            booking["owner_id"], f"{booking['renter_name']} paid you {money(amount)} for the {car}.", "/bookings"
        )
        return amount

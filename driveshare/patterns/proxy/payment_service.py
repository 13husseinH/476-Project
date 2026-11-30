"""Proxy pattern: the Subject interface that both the real service and the proxy implement."""

from abc import ABC, abstractmethod


class PaymentError(Exception):
    """A payment that was refused. The message is safe to show to the user."""


# "Subject"
class PaymentService(ABC):
    """Like IClient in the slides. Callers only ever see this interface, so
    they can't tell (and don't care) whether they got the proxy or the real thing."""

    @abstractmethod
    def pay(self, booking_id):
        """Pay for a booking. Returns the amount paid in cents, or raises PaymentError."""

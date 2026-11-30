"""Observer pattern: the ConcreteObserver, one renter watching one car."""

from ...filters import money
from ...models import notification
from .observer import Observer


# "ConcreteObserver"
class RenterWatcher(Observer):
    """Like ForecastDisplay or Investor in the slides. It gets told about every
    change to the car, and decides for itself whether its renter cares."""

    def __init__(self, renter_id, target_price_cents=None):
        self.renter_id = renter_id
        self.target_price_cents = target_price_cents

    def update(self, subject):
        if subject.last_change == "price" and self._price_hit_target(subject):
            notification.add(
                self.renter_id,
                f"Price drop: the {subject.title} is now {money(subject.daily_price_cents)}/day.",
                f"/cars/{subject.car_id}",
            )
        elif subject.last_change == "availability":
            notification.add(
                self.renter_id, f"The {subject.title} you're watching has dates available.", f"/cars/{subject.car_id}"
            )

    def _price_hit_target(self, subject):
        # only drops count. Without a target, any drop is worth a heads up.
        # With one, the new price has to be at or under it.
        if subject.daily_price_cents >= subject.previous_price_cents:
            return False
        return self.target_price_cents is None or subject.daily_price_cents <= self.target_price_cents

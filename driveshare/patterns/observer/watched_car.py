"""Observer pattern: the ConcreteSubject, a car that renters can watch."""

from ...models import car as car_model
from ...models import watch as watch_model
from .renter_watcher import RenterWatcher
from .subject import Subject


# "ConcreteSubject"
class WatchedCar(Subject):
    """Like WeatherData: it holds the state (price, what just changed), and
    every change goes through a method that ends with notify_observers().
    Changing a car's price or availability anywhere else would skip the watchers,
    so the controllers always go through here."""

    def __init__(self, car):
        self.car_id = car["id"]
        self.title = f"{car['year']} {car['model']}"
        self.daily_price_cents = car["daily_price_cents"]
        self.previous_price_cents = car["daily_price_cents"]
        self.last_change = None  # "price" or "availability", so observers know what happened
        self._observers = []

    @classmethod
    def load(cls, car_id):
        """Build the subject for a car and register a RenterWatcher for every watch row.

        The observer list lives in the DB (the watches table) instead of in
        memory, otherwise every watch would vanish on a server restart.
        """
        subject = cls(car_model.get(car_id))
        for w in watch_model.list_for_car(car_id):
            subject.register_observer(RenterWatcher(w["renter_id"], w["target_price_cents"]))
        return subject

    # ---- Subject interface --------------------------------------------------

    def register_observer(self, observer):
        self._observers.append(observer)

    def remove_observer(self, observer):
        if observer in self._observers:
            self._observers.remove(observer)

    def notify_observers(self):
        for observer in self._observers:
            observer.update(self)

    # ---- state changes (like setMeasurements in the slides) ---------------------

    def set_price(self, new_price_cents):
        car_model.update_price(self.car_id, new_price_cents)
        self.previous_price_cents = self.daily_price_cents
        self.daily_price_cents = new_price_cents
        self.last_change = "price"
        self.notify_observers()

    def add_availability(self, start, end):
        car_model.add_availability(self.car_id, start, end)
        self.availability_opened()

    def availability_opened(self):
        """Dates opened up without a new range being added, e.g. a booking got declined or expired."""
        self.last_change = "availability"
        self.notify_observers()

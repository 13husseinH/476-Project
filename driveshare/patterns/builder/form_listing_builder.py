"""Builder pattern: a ConcreteBuilder that builds a listing from the owner's "list a car" form."""

from ...timeutil import today_utc
from ...validation import parse_date, parse_dollars, parse_int
from .car_listing import CarListing
from .listing_builder import VEHICLE_TYPES, ListingBuilder


# "ConcreteBuilder"
class FormListingBuilder(ListingBuilder):
    """Pulls each part out of the submitted form and checks it as it goes.

    Problems go into self.errors instead of raising, so the form can show
    every mistake at once instead of one at a time.
    """

    def __init__(self, owner_id, form):
        self._form = form
        self._listing = CarListing(owner_id=owner_id)
        self.errors = {}

    def _text(self, name):
        return (self._form.get(name) or "").strip()

    def build_details(self):
        self._listing.model = self._text("model") or None
        if not self._listing.model:
            self.errors["model"] = "Enter the make and model."

        # next year's models go on sale early, so allow +1
        self._listing.year = parse_int(self._text("year"), 1950, today_utc().year + 1)
        if self._listing.year is None:
            self.errors["year"] = "Enter a valid year."

        self._listing.mileage = parse_int(self._text("mileage"), 0, 1_000_000)
        if self._listing.mileage is None:
            self.errors["mileage"] = "Enter the mileage as a whole number."

        self._listing.vehicle_type = self._text("vehicle_type")
        if self._listing.vehicle_type not in VEHICLE_TYPES:
            self.errors["vehicle_type"] = "Pick a vehicle type."

    def build_location(self):
        self._listing.pickup_location = self._text("pickup_location") or None
        if not self._listing.pickup_location:
            self.errors["pickup_location"] = "Enter a pickup location."

    def build_price(self):
        self._listing.daily_price_cents = parse_dollars(self._text("daily_price"))
        if self._listing.daily_price_cents is None:
            self.errors["daily_price"] = "Enter a daily price, like 45 or 45.50."

    def build_availability(self):
        start = parse_date(self._text("available_from"))
        end = parse_date(self._text("available_until"))
        if start is None or end is None:
            self.errors["availability"] = "Pick the dates the car is available."
        elif start < today_utc():
            self.errors["availability"] = "Availability can't start in the past."
        elif end <= start:
            self.errors["availability"] = "The end date has to be after the start date."
        else:
            self._listing.add_availability(start, end)

    def build_extras(self):
        # all optional. A blank field just means the owner skipped it.
        self._listing.color = self._text("color") or None
        self._listing.description = self._text("description") or None
        if self._text("seats"):
            self._listing.seats = parse_int(self._text("seats"), 1, 15)
            if self._listing.seats is None:
                self.errors["seats"] = "Seats should be between 1 and 15."

    def get_result(self):
        return self._listing

"""Builder pattern: a second ConcreteBuilder, for the demo data.

Like MiniVan vs SportsCar in the slides: the same Director runs the same
steps, but this builder gets its values from a dict in seed.py instead of a
form. It also trusts its input, since we wrote it ourselves.
"""

from datetime import timedelta

from ...timeutil import today_utc
from .car_listing import CarListing
from .listing_builder import ListingBuilder


# "ConcreteBuilder"
class SeedListingBuilder(ListingBuilder):
    """Builds a demo listing that's available for the next couple of months."""

    AVAILABLE_DAYS = 90

    def __init__(self, owner_id, spec):
        self._spec = spec
        self._listing = CarListing(owner_id=owner_id)

    def build_details(self):
        self._listing.model = self._spec["model"]
        self._listing.year = self._spec["year"]
        self._listing.mileage = self._spec["mileage"]
        self._listing.vehicle_type = self._spec["type"]

    def build_location(self):
        self._listing.pickup_location = self._spec["location"]

    def build_price(self):
        self._listing.daily_price_cents = self._spec["price_cents"]

    def build_availability(self):
        # relative to today, so the demo still has open dates whenever we run it
        start = today_utc()
        self._listing.add_availability(start, start + timedelta(days=self.AVAILABLE_DAYS))

    def build_extras(self):
        # .get() because not every demo car has every extra, which is the point
        self._listing.color = self._spec.get("color")
        self._listing.seats = self._spec.get("seats")
        self._listing.description = self._spec.get("description")

    def get_result(self):
        return self._listing

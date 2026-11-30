"""Builder pattern: the Product, a car listing put together one part at a time."""

from dataclasses import dataclass, field


# "Product"
@dataclass
class CarListing:
    """The finished listing. Like `Vehicle` in the slides, it doesn't know how
    it was assembled. The builders fill it in and models/car.py saves it."""

    owner_id: int = None
    model: str = None
    year: int = None
    mileage: int = None
    vehicle_type: str = None
    pickup_location: str = None
    daily_price_cents: int = None

    # optional parts. They stay None unless a builder adds them.
    color: str = None
    seats: int = None
    description: str = None

    # list of (start_date, end_date) pairs, end exclusive
    availability: list = field(default_factory=list)

    def add_availability(self, start, end):
        """Same idea as Vehicle.Add(part) in the slides."""
        self.availability.append((start, end))

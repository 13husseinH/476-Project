"""Builder pattern: the abstract Builder, one method per part of a listing."""

from abc import ABC, abstractmethod

VEHICLE_TYPES = ["sedan", "suv", "truck", "coupe", "minivan", "convertible"]


# "Builder"
class ListingBuilder(ABC):
    """Same shape as VehicleBuilder in the slides (BuildDoors, BuildSeat,
    BuildWheel, GetResult). Each concrete builder decides where the values
    for each part come from."""

    @abstractmethod
    def build_details(self):
        """Model, year, mileage, and type."""

    @abstractmethod
    def build_location(self):
        """Where the renter picks the car up."""

    @abstractmethod
    def build_price(self):
        """Daily price."""

    @abstractmethod
    def build_availability(self):
        """At least one date range when the car can be rented."""

    @abstractmethod
    def build_extras(self):
        """The optional stuff: color, seats, description. Anything missing just stays None."""

    @abstractmethod
    def get_result(self):
        """Hand back the finished CarListing."""

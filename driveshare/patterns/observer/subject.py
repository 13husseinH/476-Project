"""Observer pattern: the Subject interface."""

from abc import ABC, abstractmethod


# "Subject"
class Subject(ABC):
    """Same three methods as the Subject interface in the WeatherData example."""

    @abstractmethod
    def register_observer(self, observer):
        pass

    @abstractmethod
    def remove_observer(self, observer):
        pass

    @abstractmethod
    def notify_observers(self):
        """Call update() on every registered observer."""

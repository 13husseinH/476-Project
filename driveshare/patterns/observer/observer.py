"""Observer pattern: the Observer interface."""

from abc import ABC, abstractmethod


# "Observer"
class Observer(ABC):
    """In the slides, update() gets the new temperature/humidity/pressure pushed
    to it. Ours gets the subject itself (like Update(Stock) in the stock
    exercise) and reads whatever it needs, so adding a new kind of change
    doesn't mean changing every observer's method signature."""

    @abstractmethod
    def update(self, subject):
        pass

"""The Observer pattern: being told when something changes.

An observer is any object that wants to hear about changes. It
subscribes to the object that makes the changes, which then calls the
observer's notify method each time. The object making the changes never
needs to know what its observers are or what they do.

In this system the BasketRepository announces each basket added,
updated or deleted, and the ActivityLogger is an observer that writes
each one to the log.
"""

from abc import ABC, abstractmethod


class Observer(ABC):
    """What every observer must be able to do."""

    @abstractmethod
    def notify(self, observable, action, detail):
        """Hear about one change.

        observable is the object that made the change. action is what
        happened, for example "Basket added". detail says what it
        happened to.
        """

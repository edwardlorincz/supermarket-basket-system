"""Keeping a record of what the user did.

The ActivityLogger class adds one line to the log file for each thing
the user does: a load, a reset, a basket added, updated or deleted, a
download and an SQL query. The file only grows; a line is never edited
or removed. It also reads the lines back, for the Activity log page and
the Dataset page's "Last loaded" line.

A line looks like this:

    2026-11-29 18:05:40 | Basket added | 2552_2015-03-14 with 2 items
"""

import os
from datetime import datetime

from basket_system.basket_repository import BasketRepository
from basket_system.observer import Observer


class ActivityLoggerError(Exception):
    """Raised when the log file cannot be written or read."""


class ActivityLogger(Observer):
    """Writes the activity log and answers questions about it.

    It is an Observer, so it can subscribe to the BasketRepository and
    be told about each basket that is added, updated or deleted.
    """

    # The three parts of a line are separated by this.
    SEPARATOR = " | "
    TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

    # What happened, as written in the log.
    DATASET_LOADED = "Dataset loaded"
    DATABASE_RESET = "Database reset"
    LOAD_FAILED = "Dataset load failed"
    EXPORTED = "Exported"
    SQL_RUN = "SQL query run"

    # The four kinds of action, for the Activity log page's counts and
    # its Show list. The basket changes are named by BasketRepository,
    # which announces them.
    KINDS = {
        "Changes to baskets": [
            BasketRepository.BASKET_ADDED,
            BasketRepository.BASKET_UPDATED,
            BasketRepository.BASKET_DELETED,
        ],
        "Downloads": [EXPORTED],
        "SQL queries": [SQL_RUN],
        "Loads and resets": [DATASET_LOADED, DATABASE_RESET, LOAD_FAILED],
    }

    def __init__(self, log_path):
        """Remember where the log file is. Nothing is written yet."""
        self._log_path = log_path

    def log(self, action, detail, now=None):
        """Add one line to the end of the log file.

        action is what happened, for example "Basket added". detail says
        what it happened to. now is the date and time to write; it is
        only given by tests, and is the real one otherwise.

        Raises ActivityLoggerError if the file cannot be written.
        """
        if now is None:
            now = datetime.now()

        # A line break inside the detail would split it over two lines.
        detail = " ".join(detail.split())
        line = self.SEPARATOR.join(
            [now.strftime(self.TIME_FORMAT), action, detail]
        )

        try:
            folder = os.path.dirname(os.path.abspath(self._log_path))
            os.makedirs(folder, exist_ok=True)
            with open(self._log_path, "a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError:
            raise ActivityLoggerError(
                "The activity log could not be written: " + self._log_path
            )

    def notify(self, observable, action, detail):
        """Log a change announced by something this logger subscribed to.

        This is the Observer pattern: the BasketRepository calls notify
        on every observer when a basket is added, updated or deleted.
        """
        self.log(action, detail)

    def entries(self, actions=None):
        """Return the lines of the log, newest first.

        Each is {"when", "action", "detail"}, with when as a date and
        time. actions, a list such as [EXPORTED], keeps only those
        actions; None keeps every one. A line that is not one of ours
        is passed over. Empty when there is no log.

        Raises ActivityLoggerError if the file cannot be read.
        """
        if not os.path.exists(self._log_path):
            return []

        found = []
        try:
            with open(self._log_path, encoding="utf-8") as file:
                for line in file:
                    # Split twice only, so a bar in the detail stays.
                    parts = line.strip().split(self.SEPARATOR, 2)
                    if len(parts) != 3:
                        continue
                    if actions is not None and parts[1] not in actions:
                        continue
                    try:
                        when = datetime.strptime(parts[0], self.TIME_FORMAT)
                    except ValueError:
                        continue
                    found.append(
                        {"when": when, "action": parts[1], "detail": parts[2]}
                    )
        except (OSError, UnicodeDecodeError):
            raise ActivityLoggerError(
                "The activity log could not be read: " + self._log_path
            )
        # Lines are added at the end, so the newest is last in the file.
        found.reverse()
        return found

    def last_time(self, actions):
        """Return when one of actions last happened, as a date and time.

        actions is a list such as [DATASET_LOADED, DATABASE_RESET].
        Returns None if none of them is in the log, or there is no log.

        Raises ActivityLoggerError if the file cannot be read.
        """
        found = self.entries(actions)
        if len(found) == 0:
            return None
        return found[0]["when"]

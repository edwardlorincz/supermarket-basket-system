"""What the classes that write SQL about baskets share.

BasketStore is the base class of BasketRepository (which saves, finds
and changes baskets) and StatisticsQueries (which reads the summaries
behind the Statistics page). It holds the three things both need, so
each is written once: the DatabaseManager to ask for connections, the
join that puts every basket line with its basket and item, and the
helper that runs a query and turns a database failure into this
program's own error.
"""

import sqlite3
from contextlib import closing


class BasketRepositoryError(Exception):
    """Raised when baskets cannot be read from or saved to the database."""


class BasketStore:
    """The base class for the classes that write SQL about baskets."""

    # Every basket line with its basket and item, ready for a WHERE.
    BASKET_LINES = (
        "FROM transactions "
        "INNER JOIN basket_items "
        "ON basket_items.transaction_id = transactions.id "
        "INNER JOIN items ON items.id = basket_items.item_id"
    )

    def __init__(self, database_manager):
        """Remember the DatabaseManager to ask for connections."""
        self._database_manager = database_manager

    def _read(self, sql, values, failure):
        """Run one query and return every row it gives.

        failure starts the message if the database cannot be read.
        Raises BasketRepositoryError in that case.
        """
        try:
            with closing(self._database_manager.connect()) as con:
                return con.execute(sql, values).fetchall()
        except sqlite3.Error as error:
            raise BasketRepositoryError(failure + ": " + str(error))

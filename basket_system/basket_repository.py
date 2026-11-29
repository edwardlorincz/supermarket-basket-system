"""Storing baskets in the database.

The BasketRepository class is the only class that writes SQL about
baskets. Every other class asks it, so no SQL is written anywhere else.

Part 1 (this file so far): putting the cleaned records into the four
tables, and counting the baskets. Finding, adding, updating and deleting
baskets are added with the Records page.
"""

import sqlite3
from contextlib import closing


class BasketRepositoryError(Exception):
    """Raised when the baskets cannot be saved to the database."""


class BasketRepository:
    """Saves baskets in the database, through the DatabaseManager."""

    # Emptied in this order, so no row is removed while another row
    # still points to it.
    TABLES_TO_EMPTY = ["basket_items", "transactions", "items", "members"]

    ADD_MEMBER = "INSERT INTO members (member_number) VALUES (?)"
    ADD_ITEM = "INSERT INTO items (name) VALUES (?)"
    ADD_BASKET = (
        "INSERT INTO transactions (basket_code, member_number, date) "
        "VALUES (?, ?, ?)"
    )
    ADD_BASKET_ITEM = (
        "INSERT INTO basket_items (transaction_id, item_id, quantity) "
        "VALUES (?, ?, ?)"
    )

    def __init__(self, database_manager):
        """Remember the DatabaseManager to ask for connections."""
        self._database_manager = database_manager

    def replace_all_baskets(self, records):
        """Empty the four tables and fill them from records.

        records is the list from DataCleaner.clean(). It is all or
        nothing: if any record cannot be saved, the database is left
        exactly as it was before.

        Raises BasketRepositoryError if the records cannot be saved.
        """
        # A set keeps each member, item and basket once, however many
        # records mention it.
        members = set()
        items = set()
        baskets = set()
        for record in records:
            members.add(record["member_number"])
            items.add(record["item"])
            baskets.add((record["member_number"], record["date"]))

        member_rows = []
        for member_number in sorted(members):
            member_rows.append((member_number,))

        item_rows = []
        for name in sorted(items):
            item_rows.append((name,))

        basket_rows = []
        for member_number, date in sorted(baskets):
            code = self._basket_code(member_number, date)
            basket_rows.append((code, member_number, date))

        try:
            with closing(self._database_manager.connect()) as con:
                # "with con:" saves everything at the end, or undoes
                # everything if any statement fails.
                with con:
                    for table in self.TABLES_TO_EMPTY:
                        con.execute("DELETE FROM " + table)

                    con.executemany(self.ADD_MEMBER, member_rows)
                    con.executemany(self.ADD_ITEM, item_rows)
                    con.executemany(self.ADD_BASKET, basket_rows)

                    # The database has now given each item and basket
                    # an id. A basket line needs both.
                    item_ids = {}
                    for item_id, name in con.execute(
                        "SELECT id, name FROM items"
                    ).fetchall():
                        item_ids[name] = item_id

                    basket_ids = {}
                    for basket_id, code in con.execute(
                        "SELECT id, basket_code FROM transactions"
                    ).fetchall():
                        basket_ids[code] = basket_id

                    basket_item_rows = []
                    for record in records:
                        code = self._basket_code(
                            record["member_number"], record["date"]
                        )
                        basket_item_rows.append((
                            basket_ids[code],
                            item_ids[record["item"]],
                            record["quantity"],
                        ))
                    con.executemany(self.ADD_BASKET_ITEM, basket_item_rows)
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The baskets could not be saved, so the database was "
                "left as it was: " + str(error)
            )

    def count_baskets(self):
        """Return how many baskets the database holds.

        Raises BasketRepositoryError if the database cannot be read.
        """
        try:
            with closing(self._database_manager.connect()) as con:
                row = con.execute(
                    "SELECT COUNT(*) FROM transactions"
                ).fetchone()
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The baskets could not be counted: " + str(error)
            )
        return row[0]

    def _basket_code(self, member_number, date):
        """Return the code for one member's basket on one date.

        For example member 1808 on 2015-07-21 is "1808_2015-07-21".
        """
        return str(member_number) + "_" + date

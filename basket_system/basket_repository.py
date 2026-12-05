"""Storing baskets in the database.

The BasketRepository class writes the SQL that saves, finds and changes
baskets. With StatisticsQueries, which reads the summaries, it is
where the SQL statements about baskets are written; every other class
asks them. (Filter writes the one part they share: the WHERE and
HAVING text for the user's choices.)

It loads the cleaned records, finds baskets through a Filter, and adds,
updates and deletes single baskets. Each change is all or nothing, and
each is announced to whoever has subscribed (the Observer pattern).
The summaries behind the Statistics page are in StatisticsQueries; both
classes share BasketStore, which holds what they have in common.

A basket is handed out as a dictionary:

    {"basket_code": "2552_2014-06-20", "member_number": 2552,
     "date": "2014-06-20",
     "items": [{"item": "whole milk", "quantity": 1}, ...]}
"""

import sqlite3
from contextlib import closing

from basket_system.basket_store import BasketRepositoryError, BasketStore


class BasketRepository(BasketStore):
    """Reads and saves baskets in the database, through the DatabaseManager.

    It inherits the DatabaseManager, the _read helper (used where one
    query is read on its own) and the BASKET_LINES join from BasketStore.
    """

    # What happened, as announced to the observers.
    BASKET_ADDED = "Basket added"
    BASKET_UPDATED = "Basket updated"
    BASKET_DELETED = "Basket deleted"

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
        """Remember the DatabaseManager and start with no observers."""
        super().__init__(database_manager)
        self._observers = []

    # The Observer pattern

    def subscribe(self, observer):
        """Add an observer to be told about every basket change."""
        self._observers.append(observer)

    def _notify(self, action, detail):
        """Tell every observer that a basket change has been saved."""
        for observer in self._observers:
            observer.notify(self, action, detail)

    # Loading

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

    def count_members(self):
        """Return how many members the members table holds, including
        members whose baskets have all been deleted (delete_basket keeps
        them).

        Raises BasketRepositoryError if the database cannot be read.
        """
        rows = self._read("SELECT COUNT(*) FROM members", [],
                          "The members could not be counted")
        return rows[0][0]

    def count_baskets(self):
        """Return how many baskets the database holds.

        Raises BasketRepositoryError if the database cannot be read.
        """
        rows = self._read("SELECT COUNT(*) FROM transactions", [],
                          "The baskets could not be counted")
        return rows[0][0]

    # Finding

    def find_baskets(self, basket_filter):
        """Return the baskets that pass basket_filter, newest first.

        basket_filter is a Filter; an empty one gives every basket.
        Baskets on the same date are in member number order, and each
        basket's items are in name order.

        Raises BasketRepositoryError if the database cannot be read.
        """
        join, join_values = basket_filter.item_join()
        where, where_values = basket_filter.where_clause()
        having, having_values = basket_filter.having_clause()

        find_baskets = (
            "SELECT transactions.id, transactions.basket_code, "
            "transactions.member_number, transactions.date "
            + self.BASKET_LINES + " " + join + " " + where
            + " GROUP BY transactions.id " + having
            + " ORDER BY transactions.date DESC, transactions.member_number"
        )
        find_lines = (
            "SELECT transactions.id, items.name, basket_items.quantity "
            + self.BASKET_LINES + " " + join + " " + where
            + " ORDER BY items.name"
        )

        try:
            with closing(self._database_manager.connect()) as con:
                basket_rows = con.execute(
                    find_baskets, join_values + where_values + having_values
                ).fetchall()
                line_rows = con.execute(
                    find_lines, join_values + where_values).fetchall()
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The baskets could not be read: " + str(error)
            )

        # Each basket found, looked up by its id.
        baskets_by_id = {}
        baskets = []
        for basket_id, code, member_number, date in basket_rows:
            basket = {
                "basket_code": code,
                "member_number": member_number,
                "date": date,
                "items": [],
            }
            baskets_by_id[basket_id] = basket
            baskets.append(basket)

        for basket_id, name, quantity in line_rows:
            if basket_id in baskets_by_id:
                baskets_by_id[basket_id]["items"].append(
                    {"item": name, "quantity": quantity}
                )
        return baskets

    def item_names(self, include_unused=False):
        """Return the name of every item in at least one basket, in
        order.

        An item whose last basket was deleted or changed stays in the
        items table (see delete_basket), but is left out here, so the
        item lists and the files for AI tools hold only items that are
        bought. With include_unused True, every item in the items table
        is returned, as the basket form needs to tell a new item from
        one the database already holds.
        Raises BasketRepositoryError if the database cannot be read.
        """
        sql = ("SELECT name FROM items WHERE id IN "
               "(SELECT item_id FROM basket_items) ORDER BY name")
        if include_unused:
            sql = "SELECT name FROM items ORDER BY name"
        rows = self._read(sql, [], "The items could not be read")
        names = []
        for row in rows:
            names.append(row[0])
        return names

    def years(self):
        """Return every year from the earliest basket to the latest.

        The list is empty when there are no baskets.
        Raises BasketRepositoryError if the database cannot be read.
        """
        rows = self._read("SELECT MIN(date), MAX(date) FROM transactions",
                          [], "The dates could not be read")
        earliest, latest = rows[0]
        if earliest is None:
            return []
        # A date is written year first, such as 2015-07-21.
        first_year = int(earliest.split("-")[0])
        last_year = int(latest.split("-")[0])
        return list(range(first_year, last_year + 1))

    # The SQL queries page

    # The most rows the SQL queries page is given. A query that joins
    # tables without a condition can have billions of rows; only these
    # are read, so it cannot use up the computer's memory.
    MOST_SQL_ROWS = 10000

    def run_select(self, query):
        """Run a query typed on the SQL queries page and return its result.

        Returns {"columns": the column names, "rows": the rows, "more":
        True if the query gives more than MOST_SQL_ROWS rows, of which
        only the first MOST_SQL_ROWS are returned}. This is
        the second of two locks (the first is
        InputValidator.check_select_query): the query runs on a
        connection set to read only, so the database itself refuses any
        change to the baskets or the tables, however the query is
        written. (PRAGMA query_only is beyond the lecture materials;
        agreed as an exception, build log entry 122.) Python already
        refuses two statements in one go. Read only does not stop
        every statement that is not a SELECT: a PRAGMA can still change
        a setting of the database file, and ATTACH can make an empty
        file. Those are what the first lock is for, so the page needs
        both.
        Raises BasketRepositoryError, with the reason, if the query
        cannot run or gives no table to show.
        """
        try:
            with closing(self._database_manager.connect()) as con:
                con.execute("PRAGMA query_only = ON")
                cursor = con.execute(query)
                # A statement that reads nothing (a PRAGMA setting, for
                # example) has no columns to show.
                if cursor.description is None:
                    raise BasketRepositoryError(
                        "The query could not run: it gives no table "
                        "to show"
                    )
                columns = []
                for column in cursor.description:
                    columns.append(column[0])
                # One row past the limit says whether there are more.
                rows = cursor.fetchmany(self.MOST_SQL_ROWS + 1)
        # sqlite3.Warning is what this Python version raises for two
        # statements in one go; it is not one of sqlite3.Error's kinds.
        # ValueError is what it raises for a query holding a character
        # that cannot be in SQL text (the null character).
        except (sqlite3.Error, sqlite3.Warning, ValueError) as error:
            raise BasketRepositoryError(
                "The query could not run: " + str(error)
            )
        more = len(rows) > self.MOST_SQL_ROWS
        return {"columns": columns, "rows": rows[:self.MOST_SQL_ROWS],
                "more": more}

    # Changing one basket

    def add_basket(self, member_number, date, items):
        """Save a new basket and announce it.

        date is text written YYYY-MM-DD. items is a list of
        (item name, quantity) pairs; the same item given twice is saved
        once with the quantities added. A member or item that is not in
        the database yet is created.

        Raises BasketRepositoryError, and saves nothing, if the member
        already has a basket on that date, if there are no items, or if
        the database refuses the change.
        """
        quantities = self._merge_items(items)
        code = self._basket_code(member_number, date)

        try:
            with closing(self._database_manager.connect()) as con:
                with con:
                    self._refuse_a_clash(con, member_number, date, None)
                    self._add_member_if_new(con, member_number)
                    con.execute(self.ADD_BASKET, (code, member_number, date))
                    basket_id = self._basket_id(con, code)
                    self._add_lines(con, basket_id, quantities)
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The basket could not be saved: " + str(error)
            )

        self._notify(
            self.BASKET_ADDED,
            code + " with " + self._count_of_items(quantities),
        )

    def update_basket(self, basket_code, member_number, date, items):
        """Change the member, date and items of a basket, and announce it.

        basket_code says which basket to change. The other arguments are
        its new values, given as for add_basket. If the member or date
        changes, the basket's code changes with it.

        Raises BasketRepositoryError, and changes nothing, if there is
        no such basket, if the member already has another basket on
        that date, if there are no items, or if the database refuses
        the change.
        """
        quantities = self._merge_items(items)
        new_code = self._basket_code(member_number, date)

        try:
            with closing(self._database_manager.connect()) as con:
                with con:
                    basket_id = self._basket_id(con, basket_code)
                    self._refuse_a_clash(con, member_number, date, basket_id)
                    self._add_member_if_new(con, member_number)
                    con.execute(
                        "UPDATE transactions "
                        "SET basket_code = ?, member_number = ?, date = ? "
                        "WHERE id = ?",
                        (new_code, member_number, date, basket_id),
                    )
                    con.execute(
                        "DELETE FROM basket_items WHERE transaction_id = ?",
                        (basket_id,),
                    )
                    self._add_lines(con, basket_id, quantities)
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The basket could not be updated: " + str(error)
            )

        if new_code != basket_code:
            detail = basket_code + " is now " + new_code
        else:
            detail = (
                basket_code + " now has " + self._count_of_items(quantities)
            )
        self._notify(self.BASKET_UPDATED, detail)

    def delete_basket(self, basket_code):
        """Remove a basket and its items, and announce it.

        The basket's lines are removed first and then the basket, as one
        all-or-nothing change. Its member and items stay in the database.

        Raises BasketRepositoryError, and removes nothing, if there is
        no such basket or the database refuses the change.
        """
        try:
            with closing(self._database_manager.connect()) as con:
                with con:
                    basket_id = self._basket_id(con, basket_code)
                    lines = con.execute(
                        "SELECT COUNT(*) FROM basket_items "
                        "WHERE transaction_id = ?",
                        (basket_id,),
                    ).fetchone()[0]
                    con.execute(
                        "DELETE FROM basket_items WHERE transaction_id = ?",
                        (basket_id,),
                    )
                    con.execute(
                        "DELETE FROM transactions WHERE id = ?", (basket_id,)
                    )
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The basket could not be deleted: " + str(error)
            )

        self._notify(
            self.BASKET_DELETED,
            basket_code + " with " + self._plural(lines, "item"),
        )

    # Comparing with the dataset file

    def differences_from(self, records):
        """Return how the database differs from records.

        records is the list from DataCleaner.clean(). The answer is what
        replace_all_baskets(records) would do, as a dictionary of three
        lists of basket codes, each in order:

            "to_remove": in the database but not in records
            "to_replace": in both, but with different items or quantities
            "to_add": in records but not in the database

        Raises BasketRepositoryError if the database cannot be read.
        """
        # Each basket as {item name: quantity}, looked up by its code.
        in_records = {}
        for record in records:
            code = self._basket_code(record["member_number"], record["date"])
            if code not in in_records:
                in_records[code] = {}
            in_records[code][record["item"]] = record["quantity"]

        try:
            with closing(self._database_manager.connect()) as con:
                rows = con.execute(
                    "SELECT transactions.basket_code, items.name, "
                    "basket_items.quantity " + self.BASKET_LINES
                ).fetchall()
        except sqlite3.Error as error:
            raise BasketRepositoryError(
                "The baskets could not be read: " + str(error)
            )

        in_database = {}
        for code, name, quantity in rows:
            if code not in in_database:
                in_database[code] = {}
            in_database[code][name] = quantity

        differences = {"to_remove": [], "to_replace": [], "to_add": []}
        for code in sorted(in_database):
            if code not in in_records:
                differences["to_remove"].append(code)
            elif in_database[code] != in_records[code]:
                differences["to_replace"].append(code)
        for code in sorted(in_records):
            if code not in in_database:
                differences["to_add"].append(code)
        return differences

    # Helpers for changing one basket. Each is given the open connection,
    # so everything it does is part of the caller's all-or-nothing change.

    def _merge_items(self, items):
        """Return items as {item name: quantity}, repeats added together.

        Raises BasketRepositoryError if there are no items.
        """
        quantities = {}
        for name, quantity in items:
            if name in quantities:
                quantities[name] += quantity
            else:
                quantities[name] = quantity
        if len(quantities) == 0:
            raise BasketRepositoryError("A basket needs at least one item")
        return quantities

    def _basket_id(self, con, basket_code):
        """Return the id of the basket with this code.

        Raises BasketRepositoryError if there is no such basket.
        """
        row = con.execute(
            "SELECT id FROM transactions WHERE basket_code = ?",
            (basket_code,),
        ).fetchone()
        if row is None:
            raise BasketRepositoryError(
                "There is no basket " + basket_code
            )
        return row[0]

    def _refuse_a_clash(self, con, member_number, date, own_id):
        """Raise BasketRepositoryError if the member has a basket that day.

        own_id is the id of the basket being updated, which is allowed
        to keep its own member and date; it is None for a new basket.
        """
        row = con.execute(
            "SELECT id FROM transactions "
            "WHERE member_number = ? AND date = ?",
            (member_number, date),
        ).fetchone()
        if row is not None and row[0] != own_id:
            raise BasketRepositoryError(
                "Member " + str(member_number)
                + " already has a basket on " + date
            )

    def _add_member_if_new(self, con, member_number):
        """Add the member to the members table unless already there."""
        row = con.execute(
            "SELECT member_number FROM members WHERE member_number = ?",
            (member_number,),
        ).fetchone()
        if row is None:
            con.execute(self.ADD_MEMBER, (member_number,))

    def _add_lines(self, con, basket_id, quantities):
        """Add one basket line for each item, creating new items."""
        for name, quantity in quantities.items():
            row = con.execute(
                "SELECT id FROM items WHERE name = ?", (name,)
            ).fetchone()
            if row is None:
                con.execute(self.ADD_ITEM, (name,))
                row = con.execute(
                    "SELECT id FROM items WHERE name = ?", (name,)
                ).fetchone()
            con.execute(self.ADD_BASKET_ITEM, (basket_id, row[0], quantity))

    def _count_of_items(self, quantities):
        """Return how many different items, as text such as "2 items"."""
        return self._plural(len(quantities), "item")

    def _plural(self, count, word):
        """Return count and word, with an s unless count is 1."""
        if count == 1:
            return "1 " + word
        return str(count) + " " + word + "s"

    def _basket_code(self, member_number, date):
        """Return the code for one member's basket on one date.

        For example member 1808 on 2015-07-21 is "1808_2015-07-21".
        """
        return str(member_number) + "_" + date

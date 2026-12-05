"""Tests for the DatabaseManager class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder.
"""

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from basket_system.database_manager import (
    DatabaseManager,
    DatabaseManagerError,
)


# The SQL the tests use to put rows in, written once.
ADD_MEMBER = "INSERT INTO members VALUES (?)"
ADD_ITEM = "INSERT INTO items (name) VALUES (?)"
ADD_BASKET = (
    "INSERT INTO transactions (basket_code, member_number, date) "
    "VALUES (?, ?, ?)"
)
ADD_LINE = "INSERT INTO basket_items VALUES (?, ?, ?)"
COUNT_LINES = "SELECT COUNT(*) FROM basket_items"


class DatabaseTestCase(unittest.TestCase):
    """Gives each test a temporary folder and a fresh Singleton."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "test.db")
        DatabaseManager.forget_instance()

    def tearDown(self):
        DatabaseManager.forget_instance()
        self.folder.cleanup()

    def names_of(self, kind):
        """Return the names of our tables or indexes (kind) in the database."""
        manager = DatabaseManager.get_instance()
        with closing(manager.connect()) as con:
            rows = con.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = ? AND name NOT LIKE 'sqlite_%' ORDER BY name",
                (kind,),
            ).fetchall()
        return [row[0] for row in rows]

    def columns_of(self, table):
        """Return the column names of table, in order."""
        manager = DatabaseManager.get_instance()
        with closing(manager.connect()) as con:
            rows = con.execute(
                "SELECT name FROM pragma_table_info(?)", (table,)
            ).fetchall()
        return [row[0] for row in rows]


class TestSingleton(DatabaseTestCase):

    def test_asking_twice_gives_the_same_manager(self):
        first = DatabaseManager.get_instance(self.path)
        second = DatabaseManager.get_instance()
        self.assertTrue(first is second)

    def test_asking_again_with_the_same_path_is_allowed(self):
        first = DatabaseManager.get_instance(self.path)
        second = DatabaseManager.get_instance(self.path)
        self.assertTrue(first is second)

    def test_first_call_without_a_path_is_refused(self):
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance()

    def test_a_different_second_path_is_refused(self):
        DatabaseManager.get_instance(self.path)
        other_path = os.path.join(self.folder.name, "other.db")
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance(other_path)

    def test_creating_one_directly_is_refused(self):
        with self.assertRaises(DatabaseManagerError) as caught:
            DatabaseManager(self.path)
        self.assertTrue("get_instance()" in str(caught.exception))
        self.assertFalse(os.path.exists(self.path))

    def test_creating_one_directly_after_get_instance_is_refused(self):
        first = DatabaseManager.get_instance(self.path)
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager(os.path.join(self.folder.name, "other.db"))
        self.assertTrue(DatabaseManager.get_instance() is first)

    def test_a_failed_creation_does_not_leave_the_door_open(self):
        # A folder that cannot be made: get_instance fails, and the
        # constructor still refuses a direct call afterwards.
        blocker = os.path.join(self.folder.name, "file")
        with open(blocker, "w") as file:
            file.write("x")
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance(os.path.join(blocker, "a.db"))
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager(self.path)

    def test_forget_instance_lets_a_new_one_be_made(self):
        first = DatabaseManager.get_instance(self.path)
        DatabaseManager.forget_instance()
        second = DatabaseManager.get_instance(self.path)
        self.assertFalse(first is second)

    def test_database_path_is_remembered_in_full(self):
        manager = DatabaseManager.get_instance(self.path)
        self.assertEqual(manager.database_path, os.path.abspath(self.path))


class TestSettingUp(DatabaseTestCase):

    def test_database_file_is_created(self):
        DatabaseManager.get_instance(self.path)
        self.assertTrue(os.path.exists(self.path))

    def test_missing_folder_is_created(self):
        path = os.path.join(self.folder.name, "new", "deeper", "test.db")
        DatabaseManager.get_instance(path)
        self.assertTrue(os.path.exists(path))

    def test_path_that_is_a_folder_is_refused(self):
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance(self.folder.name)

    def test_folder_that_cannot_be_made_is_refused(self):
        # A file is in the way of the folder.
        blocker = os.path.join(self.folder.name, "blocker")
        with open(blocker, "w") as file:
            file.write("not a folder")
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance(os.path.join(blocker, "test.db"))

    def test_file_that_is_not_a_database_is_refused(self):
        # SQLite opens the file, then fails at the first CREATE.
        with open(self.path, "w") as file:
            file.write("this is a text file, not a database. " * 20)
        with self.assertRaises(DatabaseManagerError):
            DatabaseManager.get_instance(self.path)

    def test_the_four_tables_exist(self):
        DatabaseManager.get_instance(self.path)
        self.assertEqual(
            self.names_of("table"),
            ["basket_items", "items", "members", "transactions"],
        )

    def test_the_two_indexes_exist(self):
        DatabaseManager.get_instance(self.path)
        self.assertEqual(self.names_of("index"), [
            "idx_basket_items_item_id",
            "idx_transactions_date",
        ])

    def test_tables_have_the_agreed_columns(self):
        DatabaseManager.get_instance(self.path)
        self.assertEqual(self.columns_of("members"), ["member_number"])
        self.assertEqual(self.columns_of("items"), ["id", "name"])
        self.assertEqual(
            self.columns_of("transactions"),
            ["id", "basket_code", "member_number", "date"],
        )
        self.assertEqual(
            self.columns_of("basket_items"),
            ["transaction_id", "item_id", "quantity"],
        )

    def test_creating_the_tables_again_keeps_the_data(self):
        manager = DatabaseManager.get_instance(self.path)
        with closing(manager.connect()) as con:
            with con:
                con.execute(ADD_MEMBER, (1808,))
        manager.create_tables()
        with closing(manager.connect()) as con:
            count = con.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        self.assertEqual(count, 1)

    def test_tables_that_cannot_be_made_again_are_reported(self):
        # The database file is gone, so connect() makes it again with
        # its tables; here making the tables fails, as a full disk
        # would make it. The connection is closed and the error is the
        # program's own.
        manager = DatabaseManager.get_instance(self.path)
        os.remove(self.path)
        opened = []

        def failing_create(con):
            opened.append(con)
            raise sqlite3.Error("disk full")

        manager._create_on = failing_create
        with self.assertRaises(DatabaseManagerError) as caught:
            manager.connect()
        self.assertTrue(str(caught.exception).startswith(
            "The database could not be opened"))
        # A closed connection refuses any further statement.
        with self.assertRaises(sqlite3.ProgrammingError):
            opened[0].execute("SELECT 1")

    def test_data_is_still_there_for_a_new_manager(self):
        manager = DatabaseManager.get_instance(self.path)
        with closing(manager.connect()) as con:
            with con:
                con.execute(ADD_MEMBER, (1808,))
        # As if the program were closed and started again.
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(self.path)
        with closing(manager.connect()) as con:
            rows = con.execute("SELECT member_number FROM members").fetchall()
        self.assertEqual(rows, [(1808,)])


class TestConnections(DatabaseTestCase):

    def test_each_call_gives_a_new_connection(self):
        manager = DatabaseManager.get_instance(self.path)
        with closing(manager.connect()) as first:
            with closing(manager.connect()) as second:
                self.assertFalse(first is second)

    def test_foreign_keys_are_switched_on(self):
        manager = DatabaseManager.get_instance(self.path)
        with closing(manager.connect()) as con:
            switched_on = con.execute("PRAGMA foreign_keys").fetchone()[0]
        self.assertEqual(switched_on, 1)


class TestRules(DatabaseTestCase):
    """The database itself refuses data that breaks the agreed rules."""

    def setUp(self):
        super().setUp()
        self.manager = DatabaseManager.get_instance(self.path)
        # One good basket: member 1808 bought 2 whole milk on 21 July 2015.
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_MEMBER, (1808,))
                con.execute(ADD_ITEM, ("whole milk",))
                con.execute(
                    ADD_BASKET, ("1808_2015-07-21", 1808, "2015-07-21")
                )
                con.execute(ADD_LINE, (1, 1, 2))

    def assert_refused(self, sql, values):
        """Check that the database refuses to run sql with values."""
        with closing(self.manager.connect()) as con:
            with self.assertRaises(sqlite3.IntegrityError):
                with con:
                    con.execute(sql, values)

    def test_the_good_basket_was_saved(self):
        with closing(self.manager.connect()) as con:
            row = con.execute(
                "SELECT transaction_id, item_id, quantity FROM basket_items"
            ).fetchone()
        self.assertEqual(row, (1, 1, 2))

    def test_basket_for_an_unknown_member_is_refused(self):
        self.assert_refused(
            ADD_BASKET, ("4000_2015-07-21", 4000, "2015-07-21")
        )

    def test_basket_line_for_an_unknown_item_is_refused(self):
        self.assert_refused(ADD_LINE, (1, 99, 1))

    def test_basket_line_for_an_unknown_basket_is_refused(self):
        self.assert_refused(ADD_LINE, (99, 1, 1))

    def test_a_date_that_is_not_real_is_refused(self):
        # The second lock behind InputValidator: no such day, no such
        # month, the wrong order, no leading zero, and no date at all.
        for date in ["2015-02-30", "2015-13-01", "21-07-2015",
                     "2015-7-21", "soon", ""]:
            with closing(self.manager.connect()) as con:
                with self.assertRaises(sqlite3.IntegrityError,
                                       msg=date) as caught:
                    with con:
                        con.execute(ADD_BASKET,
                                    ("1808_" + date, 1808, date))
            self.assertTrue("CHECK" in str(caught.exception), date)

    def test_a_leap_day_is_a_real_date(self):
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_BASKET,
                            ("1808_2016-02-29", 1808, "2016-02-29"))
            count = con.execute(
                "SELECT COUNT(*) FROM transactions"
            ).fetchone()[0]
        self.assertEqual(count, 2)

    def test_deleting_a_basket_that_still_has_lines_is_refused(self):
        self.assert_refused("DELETE FROM transactions WHERE id = ?", (1,))

    def test_deleting_the_lines_first_then_the_basket_works(self):
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(
                    "DELETE FROM basket_items WHERE transaction_id = ?", (1,)
                )
                con.execute("DELETE FROM transactions WHERE id = ?", (1,))
            count = con.execute(
                "SELECT COUNT(*) FROM transactions"
            ).fetchone()[0]
        self.assertEqual(count, 0)

    # Boundary values for quantity: 0 | 1

    def test_quantity_of_zero_is_refused(self):
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_ITEM, ("beef",))
        self.assert_refused(ADD_LINE, (1, 2, 0))

    def test_quantity_of_one_is_allowed(self):
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_ITEM, ("beef",))
                con.execute(ADD_LINE, (1, 2, 1))
            count = con.execute(COUNT_LINES).fetchone()[0]
        self.assertEqual(count, 2)

    def test_negative_quantity_is_refused(self):
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_ITEM, ("beef",))
        self.assert_refused(ADD_LINE, (1, 2, -1))

    def test_empty_item_name_is_refused(self):
        self.assert_refused(ADD_ITEM, ("",))

    def test_same_item_name_twice_is_refused(self):
        self.assert_refused(ADD_ITEM, ("whole milk",))

    def test_same_member_number_twice_is_refused(self):
        self.assert_refused(ADD_MEMBER, (1808,))

    def test_second_basket_for_same_member_and_date_is_refused(self):
        self.assert_refused(
            ADD_BASKET, ("another code", 1808, "2015-07-21")
        )

    def test_same_item_twice_in_one_basket_is_refused(self):
        self.assert_refused(ADD_LINE, (1, 1, 1))

    def test_a_refused_change_leaves_nothing_behind(self):
        # A good line and a bad one in the same transaction: neither is kept.
        with closing(self.manager.connect()) as con:
            with con:
                con.execute(ADD_ITEM, ("beef",))
            with self.assertRaises(sqlite3.IntegrityError):
                with con:
                    con.execute(ADD_LINE, (1, 2, 1))
                    con.execute(ADD_LINE, (1, 99, 1))
            count = con.execute(COUNT_LINES).fetchone()[0]
        self.assertEqual(count, 1)


class TestSchema(DatabaseTestCase):
    """schema() gives back the statements the tables and indexes were
    made with, for the schema.sql deliverable (build log entry 177)."""

    def test_four_tables_then_two_indexes_in_the_order_made(self):
        statements = DatabaseManager.get_instance(self.path).schema()
        starts = []
        for statement in statements:
            starts.append(statement.split("(")[0].strip())
        self.assertEqual(starts, [
            'CREATE TABLE "members"',
            'CREATE TABLE "items"',
            'CREATE TABLE "transactions"',
            'CREATE TABLE "basket_items"',
            'CREATE INDEX "idx_transactions_date"\n        ON "transactions"',
            'CREATE INDEX "idx_basket_items_item_id"\n        ON '
            '"basket_items"',
        ])

    def test_the_keys_and_rules_are_in_it(self):
        statements = DatabaseManager.get_instance(self.path).schema()
        transactions = statements[2]
        basket_items = statements[3]
        self.assertTrue('UNIQUE("member_number", "date")' in transactions)
        self.assertTrue("FOREIGN KEY" in transactions)
        self.assertTrue('CHECK("date" IS date("date"))' in transactions)
        self.assertTrue('PRIMARY KEY("transaction_id", "item_id")'
                        in basket_items)
        self.assertTrue('CHECK("quantity" > 0)' in basket_items)

    def test_the_statements_build_the_same_tables_again(self):
        statements = DatabaseManager.get_instance(self.path).schema()
        with closing(sqlite3.connect(":memory:")) as con:
            for statement in statements:
                con.execute(statement)
            rows = con.execute(
                "SELECT type, name FROM sqlite_master "
                "WHERE name NOT LIKE 'sqlite_%' ORDER BY rowid"
            ).fetchall()
        self.assertEqual(rows, [
            ("table", "members"), ("table", "items"),
            ("table", "transactions"), ("table", "basket_items"),
            ("index", "idx_transactions_date"),
            ("index", "idx_basket_items_item_id"),
        ])

    def test_a_damaged_database_gives_a_plain_error(self):
        manager = DatabaseManager.get_instance(self.path)
        with open(self.path, "w") as file:
            file.write("this is not a database")
        with self.assertRaises(DatabaseManagerError):
            manager.schema()

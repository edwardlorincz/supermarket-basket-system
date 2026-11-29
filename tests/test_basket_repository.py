"""Tests for the BasketRepository class (part 1: loading).

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder.
"""

import os
import tempfile
import unittest
from contextlib import closing

from basket_system.basket_repository import (
    BasketRepository,
    BasketRepositoryError,
)
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings


def make_record(member_number, date, item, quantity):
    """Return one clean record, shaped as DataCleaner gives it."""
    return {
        "member_number": member_number,
        "date": date,
        "item": item,
        "quantity": quantity,
    }


# Two members, three baskets, three items, four basket lines.
RECORDS = [
    make_record(1808, "2015-07-21", "whole milk", 2),
    make_record(1808, "2015-07-21", "beef", 1),
    make_record(1808, "2015-01-05", "whole milk", 1),
    make_record(2552, "2015-01-05", "soda", 3),
]


class TestReplaceAllBaskets(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        DatabaseManager._instance = None
        self.manager = DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        )
        self.repository = BasketRepository(self.manager)

    def tearDown(self):
        DatabaseManager._instance = None
        self.folder.cleanup()

    def fetch(self, sql):
        """Run sql and return every row it gives."""
        with closing(self.manager.connect()) as con:
            return con.execute(sql).fetchall()

    def count(self, table):
        """Return how many rows table has."""
        return self.fetch("SELECT COUNT(*) FROM " + table)[0][0]

    def member_numbers(self):
        """Return every member number stored, smallest first."""
        rows = self.fetch(
            "SELECT member_number FROM members ORDER BY member_number"
        )
        numbers = []
        for row in rows:
            numbers.append(row[0])
        return numbers

    def counts(self):
        """Return the row counts of the four tables, in a fixed order."""
        return [
            self.count("members"),
            self.count("items"),
            self.count("transactions"),
            self.count("basket_items"),
        ]

    def test_each_table_gets_the_right_number_of_rows(self):
        self.repository.replace_all_baskets(RECORDS)
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_members_and_items_are_stored_once_each(self):
        self.repository.replace_all_baskets(RECORDS)
        self.assertEqual(
            self.member_numbers(), [1808, 2552]
        )
        self.assertEqual(
            self.fetch("SELECT name FROM items ORDER BY name"),
            [("beef",), ("soda",), ("whole milk",)],
        )

    def test_basket_code_is_member_number_and_date(self):
        self.repository.replace_all_baskets(RECORDS)
        rows = self.fetch(
            "SELECT basket_code, member_number, date FROM transactions "
            "ORDER BY basket_code"
        )
        self.assertEqual(rows, [
            ("1808_2015-01-05", 1808, "2015-01-05"),
            ("1808_2015-07-21", 1808, "2015-07-21"),
            ("2552_2015-01-05", 2552, "2015-01-05"),
        ])

    def test_each_basket_line_joins_its_basket_item_and_quantity(self):
        self.repository.replace_all_baskets(RECORDS)
        rows = self.fetch(
            "SELECT transactions.basket_code, items.name, "
            "basket_items.quantity "
            "FROM basket_items "
            "INNER JOIN transactions "
            "ON transactions.id = basket_items.transaction_id "
            "INNER JOIN items ON items.id = basket_items.item_id "
            "ORDER BY transactions.basket_code, items.name"
        )
        self.assertEqual(rows, [
            ("1808_2015-01-05", "whole milk", 1),
            ("1808_2015-07-21", "beef", 1),
            ("1808_2015-07-21", "whole milk", 2),
            ("2552_2015-01-05", "soda", 3),
        ])

    def test_loading_twice_replaces_and_does_not_double(self):
        self.repository.replace_all_baskets(RECORDS)
        self.repository.replace_all_baskets(RECORDS)
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_new_records_replace_the_old_ones(self):
        self.repository.replace_all_baskets(RECORDS)
        self.repository.replace_all_baskets([
            make_record(3000, "2014-03-09", "butter", 1),
        ])
        self.assertEqual(self.counts(), [1, 1, 1, 1])
        self.assertEqual(
            self.fetch("SELECT name FROM items"), [("butter",)]
        )

    def test_empty_list_empties_the_tables(self):
        self.repository.replace_all_baskets(RECORDS)
        self.repository.replace_all_baskets([])
        self.assertEqual(self.counts(), [0, 0, 0, 0])

    def test_empty_list_on_an_empty_database(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(self.counts(), [0, 0, 0, 0])

    def test_quantities_add_up_to_the_rows_received(self):
        self.repository.replace_all_baskets(RECORDS)
        total = self.fetch("SELECT SUM(quantity) FROM basket_items")[0][0]
        self.assertEqual(total, 7)

    # All or nothing

    def test_bad_record_is_refused_and_old_data_is_untouched(self):
        self.repository.replace_all_baskets(RECORDS)
        bad_records = [
            make_record(3000, "2014-03-09", "butter", 1),
            make_record(3000, "2014-03-09", "soda", 0),
        ]
        with self.assertRaises(BasketRepositoryError):
            self.repository.replace_all_baskets(bad_records)
        self.assertEqual(self.counts(), [2, 3, 3, 4])
        self.assertEqual(self.member_numbers(), [1808, 2552])

    def test_repeated_record_is_refused(self):
        repeated = [
            make_record(1808, "2015-07-21", "whole milk", 1),
            make_record(1808, "2015-07-21", "whole milk", 1),
        ]
        with self.assertRaises(BasketRepositoryError):
            self.repository.replace_all_baskets(repeated)
        self.assertEqual(self.counts(), [0, 0, 0, 0])

    def test_error_message_is_plain_english(self):
        bad_records = [make_record(3000, "2014-03-09", "soda", 0)]
        message = ""
        try:
            self.repository.replace_all_baskets(bad_records)
        except BasketRepositoryError as error:
            message = str(error)
        self.assertTrue("could not be saved" in message)

    # Counting

    def test_count_is_zero_for_an_empty_database(self):
        self.assertEqual(self.repository.count_baskets(), 0)

    def test_count_is_the_number_of_baskets_not_lines(self):
        self.repository.replace_all_baskets(RECORDS)
        self.assertEqual(self.repository.count_baskets(), 3)

    def test_count_is_refused_when_the_database_is_damaged(self):
        with closing(self.manager.connect()) as con:
            con.execute("DROP TABLE basket_items")
            con.execute("DROP TABLE transactions")
        with self.assertRaises(BasketRepositoryError):
            self.repository.count_baskets()

    # The real dataset, from file to database

    def test_real_dataset_is_stored_in_full(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        records = cleaner.clean(rows)

        self.repository.replace_all_baskets(records)

        self.assertEqual(self.counts(), [3898, 167, 14963, 38006])
        self.assertEqual(self.repository.count_baskets(), 14963)
        total = self.fetch("SELECT SUM(quantity) FROM basket_items")[0][0]
        self.assertEqual(total, 38765)
        self.assertEqual(total, cleaner.rows_received)

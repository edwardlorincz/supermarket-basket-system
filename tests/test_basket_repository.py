"""Tests for the BasketRepository class.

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
from basket_system.filter import Filter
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


# For the summaries: five members, eight baskets, five items.
#   1000  2015-01-10  whole milk x2, bread        size 2, 3 units
#   1000  2015-02-03  whole milk, eggs            size 2, 2 units
#   1000  2015-03-20  whole milk, bread, soda     size 3, 3 units
#   2000  2015-01-10  soda x3, bread              size 2, 4 units
#   2000  2015-03-01  soda, bread                 size 2, 2 units
#   3000  2014-12-31  eggs                        size 1, 1 unit
#   4000  2015-03-20  bread, eggs, butter x2      size 3, 4 units
#   5000  2015-02-03  butter x4                   size 1, 4 units
# Bought again: 1000 whole milk (3 baskets) and bread (2);
# 2000 soda (2) and bread (2).
SUMMARY_RECORDS = [
    make_record(1000, "2015-01-10", "whole milk", 2),
    make_record(1000, "2015-01-10", "bread", 1),
    make_record(1000, "2015-02-03", "whole milk", 1),
    make_record(1000, "2015-02-03", "eggs", 1),
    make_record(1000, "2015-03-20", "whole milk", 1),
    make_record(1000, "2015-03-20", "bread", 1),
    make_record(1000, "2015-03-20", "soda", 1),
    make_record(2000, "2015-01-10", "soda", 3),
    make_record(2000, "2015-01-10", "bread", 1),
    make_record(2000, "2015-03-01", "soda", 1),
    make_record(2000, "2015-03-01", "bread", 1),
    make_record(3000, "2014-12-31", "eggs", 1),
    make_record(4000, "2015-03-20", "bread", 1),
    make_record(4000, "2015-03-20", "eggs", 1),
    make_record(4000, "2015-03-20", "butter", 2),
    make_record(5000, "2015-02-03", "butter", 4),
]


class Listener:
    """Stands in for an observer: remembers what it was told."""

    def __init__(self):
        self.heard = []

    def notify(self, observable, action, detail):
        self.heard.append((action, detail))


class RepositoryTestCase(unittest.TestCase):
    """Gives each test a throwaway database and a repository."""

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

    def codes(self, baskets):
        """Return the basket codes of baskets, in the order given."""
        found = []
        for basket in baskets:
            found.append(basket["basket_code"])
        return found


class TestReplaceAllBaskets(RepositoryTestCase):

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


class TestFindBaskets(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(RECORDS)

    def find(self, **choices):
        """Return the codes of the baskets that pass these choices."""
        return self.codes(self.repository.find_baskets(Filter(**choices)))

    def test_empty_filter_gives_every_basket_newest_first(self):
        self.assertEqual(self.find(), [
            "1808_2015-07-21", "1808_2015-01-05", "2552_2015-01-05",
        ])

    def test_a_basket_is_handed_out_whole(self):
        baskets = self.repository.find_baskets(Filter())
        self.assertEqual(baskets[0], {
            "basket_code": "1808_2015-07-21",
            "member_number": 1808,
            "date": "2015-07-21",
            "items": [
                {"item": "beef", "quantity": 1},
                {"item": "whole milk", "quantity": 2},
            ],
        })

    def test_empty_database_gives_no_baskets(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(self.find(), [])

    def test_by_member(self):
        self.assertEqual(self.find(member_number=2552), ["2552_2015-01-05"])
        self.assertEqual(self.find(member_number=4000), [])

    def test_by_item_keeps_the_whole_basket(self):
        self.assertEqual(
            self.find(item="whole milk"),
            ["1808_2015-07-21", "1808_2015-01-05"],
        )
        baskets = self.repository.find_baskets(Filter(item="beef"))
        self.assertEqual(len(baskets[0]["items"]), 2)

    def test_by_item_nobody_bought(self):
        self.assertEqual(self.find(item="caviar"), [])

    # Boundary values for the date range: the day before | the day | after

    def test_date_range_includes_both_ends(self):
        self.assertEqual(
            self.find(date_from="2015-01-05", date_to="2015-01-05"),
            ["1808_2015-01-05", "2552_2015-01-05"],
        )

    def test_date_from_one_day_later_leaves_the_day_out(self):
        self.assertEqual(
            self.find(date_from="2015-01-06"), ["1808_2015-07-21"]
        )

    def test_date_to_one_day_earlier_leaves_the_day_out(self):
        self.assertEqual(self.find(date_to="2015-01-04"), [])

    def test_by_month_and_by_year(self):
        self.assertEqual(self.find(month=7), ["1808_2015-07-21"])
        self.assertEqual(self.find(month=2), [])
        self.assertEqual(len(self.find(year=2015)), 3)
        self.assertEqual(self.find(year=2014), [])

    def test_month_does_not_match_the_day_of_the_month(self):
        # 2015-01-05 has "05" as its day, not its month.
        self.assertEqual(self.find(month=5), [])

    # Boundary values for basket size: 1 | 2 different items

    def test_by_basket_size(self):
        self.assertEqual(
            self.find(smallest_basket=2), ["1808_2015-07-21"]
        )
        self.assertEqual(
            self.find(largest_basket=1),
            ["1808_2015-01-05", "2552_2015-01-05"],
        )
        self.assertEqual(self.find(smallest_basket=3), [])

    def test_basket_size_counts_different_items_not_quantity(self):
        # 2552's basket holds 3 of one item: its size is 1.
        self.assertEqual(
            self.find(member_number=2552, largest_basket=1),
            ["2552_2015-01-05"],
        )

    def test_filters_combine(self):
        self.assertEqual(
            self.find(member_number=1808, item="whole milk", month=1),
            ["1808_2015-01-05"],
        )
        self.assertEqual(
            self.find(member_number=2552, item="whole milk"), []
        )

    def test_typed_text_cannot_run_as_sql(self):
        self.assertEqual(self.find(item="milk' OR '1'='1"), [])
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_item_names_in_order(self):
        self.assertEqual(
            self.repository.item_names(), ["beef", "soda", "whole milk"]
        )

    def test_years_from_earliest_to_latest(self):
        self.assertEqual(self.repository.years(), [2015])
        self.repository.add_basket(3000, "2013-03-09", [("butter", 1)])
        self.assertEqual(self.repository.years(), [2013, 2014, 2015])

    def test_no_years_for_an_empty_database(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(self.repository.years(), [])


class TestChangingOneBasket(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(RECORDS)
        self.listener = Listener()
        self.repository.subscribe(self.listener)

    def basket(self, code):
        """Return the basket with this code, or None."""
        for basket in self.repository.find_baskets(Filter()):
            if basket["basket_code"] == code:
                return basket
        return None

    # Adding

    def test_add_a_basket_for_a_known_member_and_items(self):
        self.repository.add_basket(
            1808, "2015-03-14", [("whole milk", 2), ("beef", 1)]
        )
        self.assertEqual(self.counts(), [2, 3, 4, 6])
        self.assertEqual(self.basket("1808_2015-03-14")["items"], [
            {"item": "beef", "quantity": 1},
            {"item": "whole milk", "quantity": 2},
        ])

    def test_add_creates_a_new_member_and_a_new_item(self):
        self.repository.add_basket(3000, "2015-03-14", [("butter", 1)])
        self.assertEqual(self.counts(), [3, 4, 4, 5])

    def test_add_merges_the_same_item_given_twice(self):
        self.repository.add_basket(
            1808, "2015-03-14", [("whole milk", 1), ("whole milk", 2)]
        )
        self.assertEqual(
            self.basket("1808_2015-03-14")["items"],
            [{"item": "whole milk", "quantity": 3}],
        )

    def test_add_is_announced(self):
        self.repository.add_basket(
            1808, "2015-03-14", [("whole milk", 2), ("beef", 1)]
        )
        self.assertEqual(
            self.listener.heard,
            [("Basket added", "1808_2015-03-14 with 2 items")],
        )

    def test_second_basket_for_a_member_on_one_date_is_refused(self):
        message = ""
        try:
            self.repository.add_basket(1808, "2015-07-21", [("soda", 1)])
        except BasketRepositoryError as error:
            message = str(error)
        self.assertEqual(
            message, "Member 1808 already has a basket on 2015-07-21"
        )
        self.assertEqual(self.counts(), [2, 3, 3, 4])
        self.assertEqual(self.listener.heard, [])

    def test_basket_with_no_items_is_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.add_basket(1808, "2015-03-14", [])
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_a_refused_add_leaves_nothing_behind(self):
        # A new member and a good item, then a quantity of zero.
        with self.assertRaises(BasketRepositoryError):
            self.repository.add_basket(
                3000, "2015-03-14", [("butter", 1), ("soda", 0)]
            )
        self.assertEqual(self.counts(), [2, 3, 3, 4])
        self.assertEqual(self.listener.heard, [])

    # Updating

    def test_update_the_items_only(self):
        self.repository.update_basket(
            "1808_2015-07-21", 1808, "2015-07-21",
            [("whole milk", 1), ("soda", 4)],
        )
        self.assertEqual(self.basket("1808_2015-07-21")["items"], [
            {"item": "soda", "quantity": 4},
            {"item": "whole milk", "quantity": 1},
        ])
        self.assertEqual(self.counts(), [2, 3, 3, 4])
        self.assertEqual(
            self.listener.heard,
            [("Basket updated", "1808_2015-07-21 now has 2 items")],
        )

    def test_update_the_date_changes_the_code_and_keeps_the_id(self):
        before = self.fetch(
            "SELECT id FROM transactions "
            "WHERE basket_code = '1808_2015-07-21'"
        )
        self.repository.update_basket(
            "1808_2015-07-21", 1808, "2015-07-22",
            [("whole milk", 2), ("beef", 1)],
        )
        after = self.fetch(
            "SELECT id FROM transactions "
            "WHERE basket_code = '1808_2015-07-22'"
        )
        self.assertEqual(before, after)
        self.assertTrue(self.basket("1808_2015-07-21") is None)
        self.assertEqual(
            self.listener.heard,
            [("Basket updated", "1808_2015-07-21 is now 1808_2015-07-22")],
        )

    def test_update_to_a_new_member_creates_the_member(self):
        self.repository.update_basket(
            "2552_2015-01-05", 3000, "2015-01-05", [("soda", 3)]
        )
        self.assertEqual(self.count("members"), 3)
        self.assertEqual(
            self.basket("3000_2015-01-05")["member_number"], 3000
        )

    def test_update_onto_another_basket_is_refused(self):
        message = ""
        try:
            self.repository.update_basket(
                "1808_2015-07-21", 1808, "2015-01-05", [("beef", 1)]
            )
        except BasketRepositoryError as error:
            message = str(error)
        self.assertEqual(
            message, "Member 1808 already has a basket on 2015-01-05"
        )
        self.assertEqual(len(self.basket("1808_2015-07-21")["items"]), 2)
        self.assertEqual(self.listener.heard, [])

    def test_update_of_a_basket_that_does_not_exist_is_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.update_basket(
                "9999_2015-01-01", 9999, "2015-01-01", [("beef", 1)]
            )
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_update_to_no_items_is_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.update_basket(
                "1808_2015-07-21", 1808, "2015-07-21", []
            )
        self.assertEqual(len(self.basket("1808_2015-07-21")["items"]), 2)

    def test_a_refused_update_leaves_the_basket_as_it_was(self):
        # The date changes, then a quantity of zero is refused.
        with self.assertRaises(BasketRepositoryError):
            self.repository.update_basket(
                "1808_2015-07-21", 1808, "2015-07-22", [("beef", 0)]
            )
        self.assertEqual(self.basket("1808_2015-07-21")["items"], [
            {"item": "beef", "quantity": 1},
            {"item": "whole milk", "quantity": 2},
        ])
        self.assertEqual(self.listener.heard, [])

    # Deleting

    def test_delete_removes_the_basket_and_its_lines(self):
        self.repository.delete_basket("1808_2015-07-21")
        self.assertTrue(self.basket("1808_2015-07-21") is None)
        self.assertEqual(self.count("transactions"), 2)
        self.assertEqual(self.count("basket_items"), 2)

    def test_delete_keeps_the_member_and_the_items(self):
        self.repository.delete_basket("2552_2015-01-05")
        self.assertEqual(self.count("members"), 2)
        self.assertEqual(self.count("items"), 3)

    def test_delete_is_announced(self):
        self.repository.delete_basket("1808_2015-07-21")
        self.repository.delete_basket("2552_2015-01-05")
        self.assertEqual(self.listener.heard, [
            ("Basket deleted", "1808_2015-07-21 with 2 items"),
            ("Basket deleted", "2552_2015-01-05 with 1 item"),
        ])

    def test_delete_of_a_basket_that_does_not_exist_is_refused(self):
        message = ""
        try:
            self.repository.delete_basket("9999_2015-01-01")
        except BasketRepositoryError as error:
            message = str(error)
        self.assertEqual(message, "There is no basket 9999_2015-01-01")
        self.assertEqual(self.counts(), [2, 3, 3, 4])
        self.assertEqual(self.listener.heard, [])

    def test_a_deleted_basket_can_be_added_again(self):
        self.repository.delete_basket("2552_2015-01-05")
        self.repository.add_basket(2552, "2015-01-05", [("soda", 3)])
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    # Observers

    def test_every_observer_is_told(self):
        second = Listener()
        self.repository.subscribe(second)
        self.repository.delete_basket("2552_2015-01-05")
        self.assertEqual(self.listener.heard, second.heard)
        self.assertEqual(len(second.heard), 1)

    def test_changes_work_with_no_observers(self):
        repository = BasketRepository(self.manager)
        repository.delete_basket("2552_2015-01-05")
        self.assertEqual(self.count("transactions"), 2)


class TestDifferencesFrom(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(RECORDS)

    def differences(self):
        """Return how the database differs from the records it was given."""
        return self.repository.differences_from(RECORDS)

    def test_nothing_differs_straight_after_a_load(self):
        self.assertEqual(
            self.differences(),
            {"to_remove": [], "to_replace": [], "to_add": []},
        )

    def test_an_added_basket_would_be_removed(self):
        self.repository.add_basket(3000, "2015-03-14", [("butter", 1)])
        self.assertEqual(self.differences()["to_remove"], ["3000_2015-03-14"])

    def test_a_deleted_basket_would_be_added(self):
        self.repository.delete_basket("2552_2015-01-05")
        self.assertEqual(self.differences()["to_add"], ["2552_2015-01-05"])

    def test_changed_items_or_quantity_would_be_replaced(self):
        self.repository.update_basket(
            "1808_2015-07-21", 1808, "2015-07-21",
            [("whole milk", 5), ("beef", 1)],
        )
        self.repository.update_basket(
            "1808_2015-01-05", 1808, "2015-01-05", [("soda", 1)]
        )
        self.assertEqual(
            self.differences()["to_replace"],
            ["1808_2015-01-05", "1808_2015-07-21"],
        )

    def test_a_moved_basket_is_one_removed_and_one_added(self):
        self.repository.update_basket(
            "2552_2015-01-05", 2552, "2015-01-06", [("soda", 3)]
        )
        self.assertEqual(self.differences(), {
            "to_remove": ["2552_2015-01-06"],
            "to_replace": [],
            "to_add": ["2552_2015-01-05"],
        })

    def test_an_edited_file_is_compared_as_it_is_now(self):
        newer_file = RECORDS + [make_record(3000, "2015-03-14", "butter", 1)]
        self.assertEqual(
            self.repository.differences_from(newer_file)["to_add"],
            ["3000_2015-03-14"],
        )

    def test_empty_database_means_everything_would_be_added(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(len(self.differences()["to_add"]), 3)

    def test_a_reset_leaves_nothing_different(self):
        self.repository.add_basket(3000, "2015-03-14", [("butter", 1)])
        self.repository.delete_basket("2552_2015-01-05")
        self.repository.replace_all_baskets(RECORDS)
        self.assertEqual(
            self.differences(),
            {"to_remove": [], "to_replace": [], "to_add": []},
        )


class TestDamagedDatabase(RepositoryTestCase):
    """Every method gives a plain error when the tables are missing."""

    def setUp(self):
        super().setUp()
        with closing(self.manager.connect()) as con:
            con.execute("DROP TABLE basket_items")
            con.execute("DROP TABLE transactions")
            con.execute("DROP TABLE items")

    def test_reading_is_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.find_baskets(Filter())
        with self.assertRaises(BasketRepositoryError):
            self.repository.item_names()
        with self.assertRaises(BasketRepositoryError):
            self.repository.years()
        with self.assertRaises(BasketRepositoryError):
            self.repository.differences_from(RECORDS)

    def test_changing_is_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.add_basket(1808, "2015-03-14", [("beef", 1)])
        with self.assertRaises(BasketRepositoryError):
            self.repository.update_basket(
                "1808_2015-07-21", 1808, "2015-07-21", [("beef", 1)]
            )
        with self.assertRaises(BasketRepositoryError):
            self.repository.delete_basket("1808_2015-07-21")


class TestSummaries(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(SUMMARY_RECORDS)

    def members(self, how_many, **choices):
        """Return (member, baskets, items bought) for the top members."""
        found = []
        for member in self.repository.member_activity(
            Filter(**choices), how_many
        ):
            found.append((member["member_number"], member["baskets"],
                          member["items_bought"]))
        return found

    def repeat_items(self, how_many, **choices):
        """Return (item, members) for the items most bought again."""
        repeats = self.repository.repeat_purchases(Filter(**choices),
                                                   how_many)
        found = []
        for item in repeats["items"]:
            found.append((item["item"], item["members"]))
        return found

    # Item counts

    def test_item_counts_in_name_order(self):
        self.assertEqual(self.repository.item_counts(Filter()), [
            {"item": "bread", "baskets": 5, "quantity": 5},
            {"item": "butter", "baskets": 2, "quantity": 6},
            {"item": "eggs", "baskets": 3, "quantity": 3},
            {"item": "soda", "baskets": 3, "quantity": 5},
            {"item": "whole milk", "baskets": 3, "quantity": 4},
        ])

    def test_item_counts_follow_the_filter(self):
        # Only 2014 is left: member 3000's basket of eggs.
        self.assertEqual(self.repository.item_counts(Filter(year=2014)),
                         [{"item": "eggs", "baskets": 1, "quantity": 1}])

    # Most active members

    def test_members_ordered_by_baskets_then_items_then_number(self):
        # 4000 and 5000 tie on 1 basket and 4 items, so member number
        # decides; 3000 also has 1 basket but fewer items.
        self.assertEqual(self.members(20), [
            (1000, 3, 8), (2000, 2, 6), (4000, 1, 4), (5000, 1, 4),
            (3000, 1, 1),
        ])

    def test_how_many_cuts_the_list(self):
        self.assertEqual(self.members(1), [(1000, 3, 8)])
        self.assertEqual(len(self.members(3)), 3)

    def test_items_bought_adds_up_the_quantities(self):
        self.assertEqual(self.members(1, member_number=5000),
                         [(5000, 1, 4)])

    def test_members_follow_the_filter(self):
        self.assertEqual(self.members(20, year=2014), [(3000, 1, 1)])

    def test_count_members(self):
        self.assertEqual(self.repository.count_members(Filter()), 5)
        self.assertEqual(
            self.repository.count_members(Filter(item="butter")), 2
        )

    # Repeat purchases

    def test_repeat_items_most_members_first_ties_in_name_order(self):
        self.assertEqual(self.repeat_items(20), [
            ("bread", 2), ("soda", 1), ("whole milk", 1),
        ])

    def test_a_member_with_two_repeats_is_counted_once(self):
        # 1000 repeats whole milk and bread; 2000 repeats soda and bread.
        repeats = self.repository.repeat_purchases(Filter(), 20)
        self.assertEqual(repeats["members_with_repeats"], 2)

    def test_repeat_items_cut_to_how_many(self):
        self.assertEqual(self.repeat_items(1), [("bread", 2)])

    def test_one_basket_with_an_item_is_not_a_repeat(self):
        # Only 2015-03 is left: nobody has two baskets in it with the
        # same item.
        repeats = self.repository.repeat_purchases(
            Filter(month=3), 20
        )
        self.assertEqual(repeats, {"members_with_repeats": 0, "items": []})

    def test_repeats_follow_the_filter(self):
        # Only member 2000 is left, who bought soda and bread again.
        self.assertEqual(self.repeat_items(20, member_number=2000),
                         [("bread", 1), ("soda", 1)])

    # Baskets per member

    def test_baskets_per_member_fewest_first(self):
        # 3000, 4000 and 5000 have 1 basket, 2000 has 2, 1000 has 3.
        self.assertEqual(self.repository.baskets_per_member(Filter()), [
            {"baskets": 1, "members": 3},
            {"baskets": 2, "members": 1},
            {"baskets": 3, "members": 1},
        ])

    def test_baskets_per_member_follow_the_filter(self):
        # Only 2015-03 is left: 1000, 2000 and 4000 have 1 basket each.
        self.assertEqual(
            self.repository.baskets_per_member(Filter(month=3)),
            [{"baskets": 1, "members": 3}],
        )

    # Baskets per day and basket sizes

    def test_baskets_per_day_earliest_first(self):
        self.assertEqual(self.repository.baskets_per_day(Filter()), [
            {"date": "2014-12-31", "baskets": 1},
            {"date": "2015-01-10", "baskets": 2},
            {"date": "2015-02-03", "baskets": 2},
            {"date": "2015-03-01", "baskets": 1},
            {"date": "2015-03-20", "baskets": 2},
        ])

    def test_baskets_per_day_follow_the_filter(self):
        self.assertEqual(
            self.repository.baskets_per_day(Filter(item="butter")), [
                {"date": "2015-02-03", "baskets": 1},
                {"date": "2015-03-20", "baskets": 1},
            ])

    def test_basket_sizes_smallest_first(self):
        self.assertEqual(self.repository.basket_sizes(Filter()), [
            {"size": 1, "baskets": 2},
            {"size": 2, "baskets": 4},
            {"size": 3, "baskets": 2},
        ])

    def test_size_counts_different_items_not_quantity(self):
        # 5000's basket holds butter x4: one item, so size 1.
        self.assertEqual(
            self.repository.basket_sizes(Filter(member_number=5000)),
            [{"size": 1, "baskets": 1}],
        )

    def test_item_filter_keeps_the_whole_basket_size(self):
        # 4000's basket is found through butter, but all 3 items count.
        self.assertEqual(
            self.repository.basket_sizes(
                Filter(item="butter", smallest_basket=2)
            ),
            [{"size": 3, "baskets": 1}],
        )

    # Nothing to summarise, and a damaged database

    def test_no_matching_baskets_give_empty_summaries(self):
        nobody = Filter(member_number=9999)
        self.assertEqual(self.repository.member_activity(nobody, 10), [])
        self.assertEqual(self.repository.count_members(nobody), 0)
        self.assertEqual(self.repository.repeat_purchases(nobody, 10),
                         {"members_with_repeats": 0, "items": []})
        self.assertEqual(self.repository.baskets_per_day(nobody), [])
        self.assertEqual(self.repository.basket_sizes(nobody), [])
        self.assertEqual(self.repository.item_counts(nobody), [])
        self.assertEqual(self.repository.baskets_per_member(nobody), [])

    def test_summaries_are_refused_when_the_database_is_damaged(self):
        with closing(self.manager.connect()) as con:
            con.execute("DROP TABLE basket_items")
        with self.assertRaises(BasketRepositoryError) as caught:
            self.repository.basket_sizes(Filter())
        self.assertTrue(
            str(caught.exception).startswith("The basket sizes could not")
        )

    def test_real_dataset_summaries(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        self.repository.replace_all_baskets(cleaner.clean(rows))
        everything = Filter()

        self.assertEqual(self.repository.count_members(everything), 3898)
        repeats = self.repository.repeat_purchases(everything, 3)
        self.assertEqual(repeats["members_with_repeats"], 1789)
        self.assertEqual(repeats["items"][0],
                         {"item": "whole milk", "members": 459})
        self.assertEqual(len(self.repository.baskets_per_day(everything)),
                         728)
        sizes = self.repository.basket_sizes(everything)
        self.assertEqual(sizes[1], {"size": 2, "baskets": 10012})
        per_member = self.repository.baskets_per_member(everything)
        self.assertEqual(per_member[0], {"baskets": 1, "members": 349})
        self.assertEqual(per_member[2], {"baskets": 3, "members": 811})
        top = self.repository.member_activity(everything, 5)
        self.assertEqual(top[0], {"member_number": 3737, "baskets": 11,
                                  "items_bought": 33})


class TestRunSelect(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(RECORDS)

    def test_a_select_gives_columns_and_rows(self):
        result = self.repository.run_select(
            "SELECT name FROM items ORDER BY name"
        )
        self.assertEqual(result, {"columns": ["name"],
                                  "rows": [("beef",), ("soda",),
                                           ("whole milk",)]})

    def test_the_database_refuses_a_change_even_without_the_check(self):
        # Lock 2: InputValidator's check is skipped here on purpose.
        for query in ["DELETE FROM basket_items",
                      "UPDATE items SET name = 'x'",
                      "WITH x AS (SELECT 1) DELETE FROM basket_items",
                      "DROP TABLE basket_items"]:
            with self.assertRaises(BasketRepositoryError) as caught:
                self.repository.run_select(query)
            self.assertTrue("readonly" in str(caught.exception), query)
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_two_statements_are_refused(self):
        with self.assertRaises(BasketRepositoryError):
            self.repository.run_select(
                "SELECT name FROM items; DELETE FROM basket_items"
            )
        self.assertEqual(self.count("basket_items"), 4)

    def test_a_query_with_a_mistake_says_why(self):
        with self.assertRaises(BasketRepositoryError) as caught:
            self.repository.run_select("SELECT name FROM basket")
        self.assertEqual(str(caught.exception),
                         "The query could not run: no such table: basket")

    def test_a_statement_with_no_table_is_refused(self):
        for query in ["PRAGMA query_only = OFF", "PRAGMA foreign_keys = OFF"]:
            with self.assertRaises(BasketRepositoryError) as caught:
                self.repository.run_select(query)
            self.assertEqual(
                str(caught.exception),
                "The query could not run: it gives no table to show",
                query,
            )
        self.assertEqual(self.counts(), [2, 3, 3, 4])

    def test_read_only_lasts_for_that_query_only(self):
        self.repository.run_select("SELECT 1")
        self.repository.add_basket(3000, "2015-02-01", [("soda", 1)])
        self.assertEqual(self.count("transactions"), 4)

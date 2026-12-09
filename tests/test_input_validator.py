"""Tests for the InputValidator class.

Run from the Project folder with:  python -m unittest

A check returns None for a valid value and a reason (text) for a bad one.
"""

import unittest
from datetime import datetime

from basket_system.input_validator import InputValidator


DATE_FORMAT = "%d-%m-%Y"
TODAY = datetime.strptime("28-11-2026", DATE_FORMAT)


class TestMemberNumber(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, value):
        """Return what the validator says about value."""
        return self.validator.check_member_number(value)

    def test_numbers_from_the_dataset_are_valid(self):
        for value in ["1808", "2552", "5000"]:
            self.assertTrue(self.check(value) is None, value)

    def test_number_given_as_a_number_is_valid(self):
        self.assertTrue(self.check(1808) is None)

    def test_spaces_around_the_number_are_allowed(self):
        self.assertTrue(self.check(" 1808 ") is None)

    def test_bad_values_are_refused(self):
        bad_values = ["", "   ", "abc", "18o8", "1808.0", "18.5", "-1808",
                      "+1808", "1,808", "1 808", "1808a", "1_808",
                      "١٨٠٨"]
        for value in bad_values:
            self.assertFalse(self.check(value) is None, value)

    # Boundary values: 999 | 1000 ... 9999 | 10000

    def test_999_is_refused(self):
        self.assertFalse(self.check("999") is None)

    def test_1000_is_valid(self):
        self.assertTrue(self.check("1000") is None)

    def test_9999_is_valid(self):
        self.assertTrue(self.check("9999") is None)

    def test_10000_is_refused(self):
        self.assertFalse(self.check("10000") is None)

    def test_zero_is_refused(self):
        self.assertFalse(self.check("0") is None)

    def test_reason_shows_the_bad_value(self):
        reason = self.check("982")
        self.assertTrue("982" in reason)


class TestDate(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, text):
        """Check text as a day-month-year date, with a fixed today."""
        return self.validator.check_date(text, DATE_FORMAT, TODAY)

    def test_dates_from_the_dataset_are_valid(self):
        for text in ["21-07-2015", "01-01-2014", "30-12-2015"]:
            self.assertTrue(self.check(text) is None, text)

    def test_a_date_before_2000_is_refused(self):
        self.assertEqual(self.check("31-12-1999"),
                         "Date cannot be before 1 January 2000: 31-12-1999")
        self.assertTrue(self.check("01-01-2000") is None)

    def test_leap_day_in_a_leap_year_is_valid(self):
        self.assertTrue(self.check("29-02-2016") is None)

    def test_spaces_around_the_date_are_allowed(self):
        self.assertTrue(self.check(" 21-07-2015 ") is None)

    def test_bad_values_are_refused(self):
        bad_values = [
            "",             # empty
            "   ",          # only spaces
            "yesterday",    # not a date
            "2015-07-21",   # year first
            "21/07/2015",   # wrong separator
            "21-07-15",     # two-digit year
            "07-21-2015",   # month and day swapped (no month 21)
            "31-02-2015",   # February has no 31st
            "29-02-2015",   # 2015 is not a leap year
            "31-04-2015",   # April has 30 days
            "00-07-2015",   # no day 0
            "21-13-2015",   # no month 13
            "21-07-2015 10:30",  # extra text
        ]
        for text in bad_values:
            self.assertFalse(self.check(text) is None, text)

    # Boundary values: today | tomorrow

    def test_today_is_valid(self):
        self.assertTrue(self.check("28-11-2026") is None)

    def test_tomorrow_is_refused(self):
        self.assertFalse(self.check("29-11-2026") is None)

    def test_real_today_is_used_when_none_is_given(self):
        text = datetime.now().strftime(DATE_FORMAT)
        self.assertTrue(self.validator.check_date(text, DATE_FORMAT) is None)
        reason = self.validator.check_date("01-01-9999", DATE_FORMAT)
        self.assertFalse(reason is None)

    def test_another_date_format_can_be_used(self):
        reason = self.validator.check_date("2015-07-21", "%Y-%m-%d", TODAY)
        self.assertTrue(reason is None)

    def test_reason_shows_an_example_date(self):
        reason = self.check("2015-07-21")
        self.assertTrue("21-07-2015" in reason)


class TestDateOrder(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, date_from, date_to):
        """Return what the validator says about this date range."""
        return self.validator.check_date_order(date_from, date_to)

    def test_from_before_to_is_valid(self):
        self.assertTrue(self.check("2015-01-01", "2015-03-31") is None)

    def test_either_end_missing_is_valid(self):
        self.assertTrue(self.check(None, "2015-03-31") is None)
        self.assertTrue(self.check("2015-01-01", None) is None)
        self.assertTrue(self.check(None, None) is None)

    # Boundary values: the day before | the same day | the day after

    def test_same_day_is_valid(self):
        self.assertTrue(self.check("2015-07-21", "2015-07-21") is None)

    def test_to_one_day_before_from_is_refused(self):
        self.assertFalse(self.check("2015-07-21", "2015-07-20") is None)

    def test_order_is_right_across_a_month_and_a_year(self):
        self.assertTrue(self.check("2015-09-30", "2015-10-01") is None)
        self.assertTrue(self.check("2014-12-31", "2015-01-01") is None)
        self.assertFalse(self.check("2015-01-01", "2014-12-31") is None)

    def test_reason_shows_both_dates(self):
        reason = self.check("2015-07-21", "2015-07-20")
        self.assertTrue("2015-07-21" in reason)
        self.assertTrue("2015-07-20" in reason)


class TestBasketSizes(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, smallest, largest):
        """Return what the validator says about this range of sizes."""
        return self.validator.check_basket_sizes(smallest, largest)

    def test_smallest_below_largest_is_valid(self):
        self.assertTrue(self.check(3, 5) is None)

    def test_either_end_missing_is_valid(self):
        self.assertTrue(self.check(None, 5) is None)
        self.assertTrue(self.check(3, None) is None)
        self.assertTrue(self.check(None, None) is None)

    # Boundary values: smallest one below | equal to | one above largest

    def test_equal_sizes_are_valid(self):
        self.assertTrue(self.check(4, 4) is None)

    def test_smallest_one_above_largest_is_refused(self):
        self.assertFalse(self.check(5, 4) is None)

    # Boundary values for one size: 0 | 1

    def test_size_of_zero_is_refused(self):
        self.assertFalse(self.check(0, 5) is None)
        self.assertFalse(self.check(None, 0) is None)

    def test_size_of_one_is_valid(self):
        self.assertTrue(self.check(1, 1) is None)

    def test_negative_size_is_refused(self):
        self.assertFalse(self.check(-2, None) is None)

    def test_reason_shows_both_sizes(self):
        reason = self.check(5, 4)
        self.assertTrue("5" in reason)
        self.assertTrue("4" in reason)


class TestFrequencyRange(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, fewest, most):
        """Return what the validator says about this frequency range."""
        return self.validator.check_frequency_range(fewest, most)

    def test_fewest_below_most_is_valid(self):
        self.assertTrue(self.check(50, 100) is None)

    def test_either_end_missing_is_valid(self):
        self.assertTrue(self.check(None, 100) is None)
        self.assertTrue(self.check(50, None) is None)
        self.assertTrue(self.check(None, None) is None)

    # Boundary values: fewest one below | equal to | one above most

    def test_fewest_one_below_most_is_valid(self):
        self.assertTrue(self.check(99, 100) is None)

    def test_equal_ends_are_valid(self):
        self.assertTrue(self.check(100, 100) is None)

    def test_fewest_one_above_most_is_refused(self):
        self.assertFalse(self.check(101, 100) is None)

    # Boundary values for one end: 0 | 1

    def test_zero_is_refused(self):
        self.assertFalse(self.check(0, None) is None)
        self.assertFalse(self.check(None, 0) is None)

    def test_one_is_valid(self):
        self.assertTrue(self.check(1, 1) is None)

    def test_reasons_name_the_frequency_range(self):
        self.assertEqual(
            self.check(101, 100),
            "The fewest baskets (101) cannot be above the most baskets "
            "(100)",
        )
        self.assertEqual(self.check(0, None),
                         "A number of baskets must be 1 or more, not 0")


class TestQuantity(unittest.TestCase):
    """A basket line holds 1 to 99 of its item (build log entry 228).
    Boundary values: 0 | 1 | 99 | 100."""

    def setUp(self):
        self.validator = InputValidator()

    def test_one_and_ninety_nine_are_valid(self):
        self.assertTrue(self.validator.check_quantity(1) is None)
        self.assertTrue(self.validator.check_quantity(99) is None)

    def test_nought_and_a_hundred_are_refused(self):
        self.assertEqual(
            self.validator.check_quantity(0),
            "Quantity must be a whole number from 1 to 99, not 0")
        self.assertEqual(
            self.validator.check_quantity(100),
            "Quantity must be a whole number from 1 to 99, not 100")

    def test_a_huge_quantity_is_shown_with_commas(self):
        self.assertEqual(
            self.validator.check_quantity(1000000000000),
            "Quantity must be a whole number from 1 to 99, "
            "not 1,000,000,000,000")

    def test_a_part_quantity_is_refused(self):
        self.assertEqual(
            self.validator.check_quantity(1.5),
            "Quantity must be a whole number from 1 to 99, not 1.5")


class TestListLength(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, length):
        """Return what the validator says about this list length."""
        return self.validator.check_list_length(length)

    def test_the_starting_length_is_valid(self):
        self.assertTrue(self.check(10) is None)

    # Boundary values: 0 | 1 at the bottom, 20 | 21 at the top

    def test_zero_is_refused(self):
        self.assertFalse(self.check(0) is None)

    def test_one_is_valid(self):
        self.assertTrue(self.check(1) is None)

    def test_twenty_is_valid(self):
        self.assertTrue(self.check(20) is None)

    def test_twenty_one_is_refused(self):
        self.assertFalse(self.check(21) is None)

    def test_minus_one_is_refused(self):
        # The database would read a limit of -1 as "every row".
        self.assertFalse(self.check(-1) is None)

    def test_reason_shows_the_length_and_the_range(self):
        reason = self.check(21)
        for text in ["21", "1", "20"]:
            self.assertTrue(text in reason)

    # More rows than 20 to show (build log entry 256): up to all of them.

    def test_every_row_can_be_shown_when_there_are_more(self):
        self.assertTrue(
            self.validator.check_list_length(167, available=167) is None)

    def test_one_more_than_there_are_is_refused(self):
        reason = self.validator.check_list_length(168, available=167)
        self.assertFalse(reason is None)
        self.assertTrue("167" in reason)

    def test_fewer_rows_than_20_still_allow_20(self):
        self.assertTrue(
            self.validator.check_list_length(20, available=3) is None)


class TestSelectQuery(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, text):
        """Return what the validator says about this query."""
        return self.validator.check_select_query(text)

    def test_select_queries_may_run(self):
        for text in ["SELECT name FROM items",
                     "select name from items",
                     "   SELECT name FROM items;",
                     "SELECT\n  name\nFROM items"]:
            self.assertTrue(self.check(text) is None, text)

    def test_queries_that_change_data_are_refused(self):
        for text in ["DELETE FROM items", "drop table items",
                     "UPDATE items SET name = 'x'",
                     "INSERT INTO items (name) VALUES ('x')",
                     "WITH x AS (SELECT 1) DELETE FROM items",
                     "/* hello */ DELETE FROM items",
                     "PRAGMA query_only = OFF"]:
            self.assertFalse(self.check(text) is None, text)

    def test_empty_query_is_refused(self):
        for text in ["", "   ", "\n"]:
            self.assertEqual(self.check(text), "Type a query to run")

    def test_select_must_be_the_whole_first_word(self):
        self.assertFalse(self.check("SELECTED FROM items") is None)
        self.assertFalse(self.check("SELECT_x FROM items") is None)

    def test_comments_and_no_space_are_allowed(self):
        for text in ["SELECT*FROM items",
                     "-- most bought\nSELECT name FROM items"]:
            self.assertTrue(self.check(text) is None, text)

    def test_an_opening_bracket_is_refused_with_the_plain_reason(self):
        # SQLite does not run a query that opens with a bracket.
        for text in ["(SELECT 1)", "((select 1))"]:
            self.assertTrue(self.check(text).startswith(
                "Only SELECT queries can be run here"), text)

    def test_only_a_comment_is_empty(self):
        self.assertEqual(self.check("-- nothing here"),
                         "Type a query to run")

    def test_reason_names_the_first_word(self):
        reason = self.check("DELETE FROM items")
        self.assertTrue("starts with DELETE" in reason)


class TestItemName(unittest.TestCase):

    def setUp(self):
        self.validator = InputValidator()

    def check(self, name):
        """Return what the validator says about name."""
        return self.validator.check_item_name(name)

    def test_names_from_the_dataset_are_valid(self):
        names = ["whole milk", "rolls/buns", "liquor (appetizer)",
                 "artif. sweetener", "uht-milk", "flower soil/fertilizer",
                 "UHT"]
        for name in names:
            self.assertTrue(self.check(name) is None, name)

    def test_a_control_character_is_refused(self):
        self.assertFalse(self.check("milk\x01x") is None)
        self.assertFalse(self.check("milk\tx") is None)

    def test_a_name_a_spreadsheet_would_run_is_refused(self):
        for name in ['=hyperlink("x")', "+milk", "-milk", "@milk"]:
            self.assertFalse(self.check(name) is None, name)
        self.assertTrue(self.check("milk-shake") is None)

    def test_the_name_of_the_ai_table_column_is_refused(self):
        self.assertFalse(self.check("basket_code") is None)
        self.assertTrue(self.check("basket code") is None)

    def test_a_semicolon_is_refused(self):
        # The basket list for AI tools joins items with one.
        self.assertEqual(self.check("milk;bread"),
                         "Item name must not contain a semicolon (;)")

    def test_bad_values_are_refused(self):
        bad_values = ["", "   ", "123", "---", "/", "42 (7)"]
        for name in bad_values:
            self.assertFalse(self.check(name) is None, name)

    def test_letters_outside_a_to_z_count(self):
        for name in ["café crème", "молоко", "γάλα"]:
            self.assertTrue(self.check(name) is None, name)

    def test_one_letter_is_enough(self):
        self.assertTrue(self.check("a") is None)

    # Boundary values: 50 characters | 51 characters

    def test_50_characters_is_valid(self):
        self.assertTrue(self.check("a" * 50) is None)

    def test_51_characters_is_refused(self):
        self.assertFalse(self.check("a" * 51) is None)

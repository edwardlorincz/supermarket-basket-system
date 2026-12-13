"""Tests for the DataCleaner class.

Run from the Project folder with:  python -m unittest
"""

import unittest

from basket_system.data_cleaner import DataCleaner
from basket_system.input_validator import InputValidator


def make_row(line, member_number, date, item):
    """Return one raw row, shaped as DataLoader gives it."""
    return {
        "line": line,
        "member_number": member_number,
        "date": date,
        "item": item,
    }


class TestTidyItemName(unittest.TestCase):

    def setUp(self):
        self.cleaner = DataCleaner(InputValidator(), "%d-%m-%Y")

    def test_a_zero_width_space_copied_from_the_page_is_removed(self):
        self.assertEqual(self.cleaner.tidy_item_name(" size:\u200blarge "),
                         "size:large")
        # The word joiner the pages put before a full stop goes too.
        self.assertEqual(self.cleaner.tidy_item_name("artif\u2060. sweetener"),
                         "artif. sweetener")

    def test_spaces_at_the_ends_are_removed(self):
        tidy = self.cleaner.tidy_item_name
        self.assertEqual(tidy("cream cheese "), "cream cheese")
        self.assertEqual(tidy("  whole milk"), "whole milk")

    def test_several_spaces_become_one(self):
        tidy = self.cleaner.tidy_item_name
        self.assertEqual(tidy("whole   milk"), "whole milk")

    def test_capitals_become_small_letters(self):
        self.assertEqual(self.cleaner.tidy_item_name("UHT-milk"), "uht-milk")
        self.assertEqual(
            self.cleaner.tidy_item_name("Instant food products"),
            "instant food products",
        )

    def test_tidy_name_is_left_alone(self):
        tidy = self.cleaner.tidy_item_name
        self.assertEqual(tidy("rolls/buns"), "rolls/buns")

    def test_only_spaces_becomes_empty(self):
        self.assertEqual(self.cleaner.tidy_item_name("   "), "")

    def test_tidying_twice_changes_nothing_more(self):
        once = self.cleaner.tidy_item_name("  Whole   Milk ")
        self.assertEqual(self.cleaner.tidy_item_name(once), once)


class TestClean(unittest.TestCase):

    def setUp(self):
        self.cleaner = DataCleaner(InputValidator(), "%d-%m-%Y")

    # Good rows

    def test_good_row_becomes_a_record(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "tropical fruit"),
        ])
        self.assertEqual(records, [{
            "member_number": 1808,
            "date": "2015-07-21",
            "item": "tropical fruit",
            "quantity": 1,
        }])

    def test_rows_past_the_ninety_ninth_repeat_are_left_out(self):
        rows = []
        for number in range(101):
            rows.append(make_row(number + 2, "1808", "21-07-2015", "soda"))
        records = self.cleaner.clean(rows)
        self.assertEqual(records[0]["quantity"], 99)
        self.assertEqual(self.cleaner.repeats_merged, 98)
        self.assertEqual(len(self.cleaner.rejected), 2)
        line, reasons = self.cleaner.rejected[0]
        self.assertEqual(line, 101)
        self.assertEqual(reasons, [
            "Quantity must be a whole number from 1 to 99, not 100 (the "
            "same member, date and item is already on 99 rows)"])
        # Every row is still accounted for: kept + merged + left out.
        self.assertEqual(1 + 98 + 2, len(rows))

    def test_member_number_becomes_a_whole_number(self):
        records = self.cleaner.clean([
            make_row(2, " 1808 ", "21-07-2015", "tropical fruit"),
        ])
        self.assertEqual(records[0]["member_number"], 1808)

    def test_date_is_rewritten_year_first(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "05-01-2015", "whole milk"),
            make_row(3, "1808", "30-12-2014", "whole milk"),
        ])
        self.assertEqual(records[0]["date"], "2015-01-05")
        self.assertEqual(records[1]["date"], "2014-12-30")

    def test_records_keep_the_order_of_the_file(self):
        records = self.cleaner.clean([
            make_row(2, "3000", "21-07-2015", "whole milk"),
            make_row(3, "1000", "21-07-2015", "beef"),
            make_row(4, "2000", "21-07-2015", "soda"),
        ])
        self.assertEqual(
            [record["member_number"] for record in records],
            [3000, 1000, 2000],
        )

    def test_empty_list_gives_no_records(self):
        self.assertEqual(self.cleaner.clean([]), [])
        self.assertEqual(self.cleaner.rows_received, 0)
        self.assertEqual(self.cleaner.records_produced, 0)

    # Rejected rows

    def test_bad_member_number_is_rejected(self):
        records = self.cleaner.clean([
            make_row(2, "982", "21-07-2015", "whole milk"),
        ])
        self.assertEqual(records, [])
        self.assertEqual(len(self.cleaner.rejected), 1)
        line, reasons = self.cleaner.rejected[0]
        self.assertEqual(line, 2)
        self.assertEqual(len(reasons), 1)
        self.assertTrue("Member number" in reasons[0])

    def test_bad_date_is_rejected(self):
        self.cleaner.clean([
            make_row(7, "1808", "31-02-2015", "whole milk"),
        ])
        line, reasons = self.cleaner.rejected[0]
        self.assertEqual(line, 7)
        self.assertTrue("Date" in reasons[0])

    def test_bad_item_name_is_rejected(self):
        self.cleaner.clean([
            make_row(9, "1808", "21-07-2015", "   "),
        ])
        line, reasons = self.cleaner.rejected[0]
        self.assertEqual(line, 9)
        self.assertTrue("Item name" in reasons[0])

    def test_every_problem_with_a_row_is_reported(self):
        self.cleaner.clean([
            make_row(5, "abc", "not a date", "123"),
        ])
        line, reasons = self.cleaner.rejected[0]
        self.assertEqual(line, 5)
        self.assertEqual(len(reasons), 3)

    def test_good_rows_are_kept_when_another_is_rejected(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "982", "21-07-2015", "whole milk"),
            make_row(4, "2552", "05-01-2015", "beef"),
        ])
        self.assertEqual(len(records), 2)
        self.assertEqual(self.cleaner.rows_received, 3)
        self.assertEqual(len(self.cleaner.rejected), 1)
        self.assertEqual(self.cleaner.records_produced, 2)

    # Tidied names

    def test_name_changes_are_listed_with_row_counts(self):
        self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "cream cheese "),
            make_row(3, "2552", "05-01-2015", "cream cheese "),
            make_row(4, "2300", "19-09-2015", "UHT-milk"),
            make_row(5, "2300", "19-09-2015", "whole milk"),
        ])
        self.assertEqual(self.cleaner.name_changes, [
            ("cream cheese ", "cream cheese", 2),
            ("UHT-milk", "uht-milk", 1),
        ])

    def test_no_name_changes_when_names_are_tidy(self):
        self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
        ])
        self.assertEqual(self.cleaner.name_changes, [])

    # Repeated rows

    def test_two_copies_merge_to_quantity_two(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "1808", "21-07-2015", "whole milk"),
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["quantity"], 2)
        self.assertEqual(self.cleaner.repeats_merged, 1)

    def test_three_and_four_copies(self):
        rows = []
        for line in range(2, 5):
            rows.append(make_row(line, "1808", "21-07-2015", "whole milk"))
        for line in range(5, 9):
            rows.append(make_row(line, "2552", "05-01-2015", "beef"))
        records = self.cleaner.clean(rows)
        self.assertEqual(records[0]["quantity"], 3)
        self.assertEqual(records[1]["quantity"], 4)
        self.assertEqual(self.cleaner.repeats_merged, 5)

    def test_copies_do_not_have_to_be_next_to_each_other(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "2552", "05-01-2015", "beef"),
            make_row(4, "1808", "21-07-2015", "whole milk"),
        ])
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["quantity"], 2)

    def test_names_that_differ_only_by_spaces_or_capitals_merge(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "1808", "21-07-2015", " Whole  Milk "),
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["quantity"], 2)

    def test_different_member_date_or_item_does_not_merge(self):
        records = self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "1809", "21-07-2015", "whole milk"),
            make_row(4, "1808", "22-07-2015", "whole milk"),
            make_row(5, "1808", "21-07-2015", "beef"),
        ])
        self.assertEqual(len(records), 4)
        self.assertEqual(self.cleaner.repeats_merged, 0)

    # The counts

    def test_counts_add_up(self):
        self.cleaner.clean([
            make_row(2, "1808", "21-07-2015", "whole milk"),
            make_row(3, "1808", "21-07-2015", "whole milk"),
            make_row(4, "982", "21-07-2015", "whole milk"),
            make_row(5, "2552", "05-01-2015", "beef"),
        ])
        cleaner = self.cleaner
        self.assertEqual(
            cleaner.rows_received,
            cleaner.records_produced + cleaner.repeats_merged
            + len(cleaner.rejected),
        )

    def test_cleaning_again_starts_the_counts_again(self):
        rows = [
            make_row(2, "1808", "21-07-2015", "cream cheese "),
            make_row(3, "1808", "21-07-2015", "cream cheese "),
            make_row(4, "982", "21-07-2015", "beef"),
        ]
        self.cleaner.clean(rows)
        self.cleaner.clean(rows)
        self.assertEqual(self.cleaner.repeats_merged, 1)
        self.assertEqual(len(self.cleaner.rejected), 1)
        self.assertEqual(
            self.cleaner.name_changes, [("cream cheese ", "cream cheese", 2)]
        )

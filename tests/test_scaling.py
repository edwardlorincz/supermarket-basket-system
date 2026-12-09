"""Tests for the scaling script (scaling.py, build log entry 297).

Run from the Project folder with:  python -m unittest

The script's results only mean something if each copy of the rows is
cleaned as new rows (none merged as a repeat of another) and if every
stage runs on the copied data. These tests check both on a small
sample, so they take a second, not the script's minute.
"""

import unittest

from basket_system.data_cleaner import DataCleaner
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings
from scaling import STAGES, copied_rows, run_size


def row(line, member_number, date, item):
    """Return one raw row, shaped as DataLoader gives it."""
    return {"line": line, "member_number": member_number, "date": date,
            "item": item}


ROWS = [
    row(2, "1808", "21-07-2015", "whole milk"),
    row(3, "1808", "21-07-2015", "soda"),
    row(4, "2552", "05-01-2015", "whole milk"),
    row(5, "2552", "05-01-2015", "yogurt"),
]


class TestCopiedRows(unittest.TestCase):

    def test_each_copy_has_its_own_item_names_and_lines(self):
        copied = copied_rows(ROWS, 3)
        self.assertEqual(len(copied), 12)
        self.assertEqual([entry["item"] for entry in copied[4:6]],
                         ["whole milk 2", "soda 2"])
        self.assertEqual(copied[8]["item"], "whole milk 3")
        lines = [entry["line"] for entry in copied]
        self.assertEqual(len(set(lines)), 12)

    def test_the_rows_given_are_not_changed(self):
        copied_rows(ROWS, 2)
        self.assertEqual(ROWS[0]["item"], "whole milk")

    def test_no_copy_is_merged_as_a_repeat(self):
        cleaner = DataCleaner(InputValidator(), "%d-%m-%Y")
        records = cleaner.clean(copied_rows(ROWS, 2))
        self.assertEqual(len(records), 8)
        self.assertEqual(set(entry["quantity"] for entry in records), {1})


class TestRunSize(unittest.TestCase):

    def test_every_stage_runs_on_the_copied_data(self):
        settings = Settings("settings.ini")
        records = DataCleaner(InputValidator(),
                              settings.date_format).clean(ROWS)
        times, sizes = run_size(ROWS, records, 2, settings)
        self.assertEqual(len(times), len(STAGES))
        self.assertTrue(all(seconds >= 0 for seconds in times))
        # 8 rows; 2 baskets in each copy; 3 items in each copy.
        self.assertEqual(sizes[:3], (8, 4, 6))


if __name__ == "__main__":
    unittest.main()

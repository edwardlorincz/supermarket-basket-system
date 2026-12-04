"""Tests for the DataLoader class.

Run from the Project folder with:  python -m unittest
"""

import os
import tempfile
import unittest

from basket_system.data_loader import DataLoader, DataLoadError


GOOD_FILE = (
    "Member_number,Date,itemDescription\n"
    "1808,21-07-2015,tropical fruit\n"
    "2552,05-01-2015,whole milk\n"
    "2300,19-09-2015,pip fruit\n"
)


class TestDataLoader(unittest.TestCase):

    def setUp(self):
        """Make an empty folder for this test's dataset file."""
        self.folder = tempfile.TemporaryDirectory()
        self.file_path = os.path.join(self.folder.name, "dataset.csv")

    def tearDown(self):
        """Remove the folder and everything in it."""
        self.folder.cleanup()

    def write_file(self, text):
        """Write text as this test's dataset file."""
        with open(self.file_path, "w") as file:
            file.write(text)

    # A good file

    def test_good_file_returns_every_row(self):
        self.write_file(GOOD_FILE)
        rows = DataLoader(self.file_path).load()
        self.assertEqual(len(rows), 3)

    def test_values_are_kept_as_text(self):
        self.write_file(GOOD_FILE)
        rows = DataLoader(self.file_path).load()
        self.assertEqual(rows[0]["member_number"], "1808")
        self.assertEqual(rows[0]["date"], "21-07-2015")
        self.assertEqual(rows[0]["item"], "tropical fruit")

    def test_values_are_not_tidied(self):
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015, Whole Milk \n"
        )
        rows = DataLoader(self.file_path).load()
        self.assertEqual(rows[0]["item"], " Whole Milk ")

    def test_line_numbers_count_the_headings_as_line_one(self):
        self.write_file(GOOD_FILE)
        rows = DataLoader(self.file_path).load()
        self.assertEqual(rows[0]["line"], 2)
        self.assertEqual(rows[2]["line"], 4)

    def test_line_numbers_are_right_after_blank_lines(self):
        # Lines 3, 4 and 6 are blank. The reader passes over them, but
        # each row and each skipped row keeps the number of the line it
        # is really on.
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015,tropical fruit\n"
            "\n"
            "\n"
            "2552,05-01-2015,whole milk\n"
            "\n"
            "2300,19-09-2015\n"
            "1187,01-02-2015,pip fruit\n"
        )
        loader = DataLoader(self.file_path)
        rows = loader.load()
        lines = []
        for row in rows:
            lines.append(row["line"])
        self.assertEqual(lines, [2, 5, 8])
        self.assertEqual(loader.skipped, [(7, "a value is missing")])
        # Blank lines are not rows.
        self.assertEqual(loader.rows_read, 4)

    def test_a_value_over_two_lines_takes_its_last_line(self):
        self.write_file(
            "Member_number,Date,itemDescription\n"
            '1808,21-07-2015,"tropical\nfruit"\n'
            "2552,05-01-2015,whole milk\n"
        )
        rows = DataLoader(self.file_path).load()
        self.assertEqual(rows[0]["item"], "tropical\nfruit")
        self.assertEqual(rows[0]["line"], 3)
        self.assertEqual(rows[1]["line"], 4)

    def test_rows_read_and_nothing_skipped(self):
        self.write_file(GOOD_FILE)
        loader = DataLoader(self.file_path)
        loader.load()
        self.assertEqual(loader.rows_read, 3)
        self.assertEqual(loader.skipped, [])

    def test_columns_in_a_different_order(self):
        self.write_file(
            "Date,itemDescription,Member_number\n"
            "21-07-2015,tropical fruit,1808\n"
        )
        rows = DataLoader(self.file_path).load()
        self.assertEqual(rows[0]["member_number"], "1808")
        self.assertEqual(rows[0]["item"], "tropical fruit")

    def test_file_saved_by_excel(self):
        with open(self.file_path, "w", encoding="utf-8-sig") as file:
            file.write(GOOD_FILE)
        rows = DataLoader(self.file_path).load()
        self.assertEqual(len(rows), 3)

    def test_headings_but_no_rows(self):
        self.write_file("Member_number,Date,itemDescription\n")
        loader = DataLoader(self.file_path)
        self.assertEqual(loader.load(), [])
        self.assertEqual(loader.rows_read, 0)

    def test_loading_twice_does_not_double_the_counts(self):
        self.write_file(GOOD_FILE)
        loader = DataLoader(self.file_path)
        loader.load()
        loader.load()
        self.assertEqual(loader.rows_read, 3)

    # A file that cannot be used

    def test_missing_file(self):
        loader = DataLoader(os.path.join(self.folder.name, "not_there.csv"))
        with self.assertRaises(DataLoadError):
            loader.load()

    def test_empty_file(self):
        self.write_file("")
        with self.assertRaises(DataLoadError):
            DataLoader(self.file_path).load()

    def test_missing_heading(self):
        self.write_file(
            "Member_number,Date\n"
            "1808,21-07-2015\n"
        )
        with self.assertRaises(DataLoadError) as caught:
            DataLoader(self.file_path).load()
        self.assertTrue("itemDescription" in str(caught.exception))

    def test_file_that_is_not_text(self):
        with open(self.file_path, "wb") as file:
            file.write(b"\xff\xfe\x00\x81\x82")
        with self.assertRaises(DataLoadError):
            DataLoader(self.file_path).load()

    def test_file_that_is_not_laid_out_as_csv(self):
        # The csv module refuses a single value this long; the loader
        # gives its own error for it, not the module's.
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015," + "x" * 200000 + "\n"
        )
        with self.assertRaises(DataLoadError) as caught:
            DataLoader(self.file_path).load()
        self.assertEqual(
            str(caught.exception),
            "Dataset file is not a readable CSV file: " + self.file_path,
        )

    def test_path_that_is_a_folder(self):
        with self.assertRaises(DataLoadError):
            DataLoader(self.folder.name).load()

    # Rows that are left out

    def test_row_with_a_value_missing_is_skipped(self):
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015,tropical fruit\n"
            "2552,05-01-2015\n"
            "2300,19-09-2015,pip fruit\n"
        )
        loader = DataLoader(self.file_path)
        rows = loader.load()
        self.assertEqual(len(rows), 2)
        self.assertEqual(loader.rows_read, 3)
        self.assertEqual(loader.skipped, [(3, "a value is missing")])

    def test_row_with_too_many_values_is_skipped(self):
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015,tropical fruit,extra\n"
            "2300,19-09-2015,pip fruit\n"
        )
        loader = DataLoader(self.file_path)
        rows = loader.load()
        self.assertEqual(len(rows), 1)
        self.assertEqual(loader.skipped, [(2, "too many values")])

    def test_blank_value_is_kept_for_the_cleaner(self):
        self.write_file(
            "Member_number,Date,itemDescription\n"
            "1808,21-07-2015,\n"
        )
        loader = DataLoader(self.file_path)
        rows = loader.load()
        self.assertEqual(rows[0]["item"], "")
        self.assertEqual(loader.skipped, [])

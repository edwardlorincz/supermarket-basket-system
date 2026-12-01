"""Tests for the Settings class.

Run from the Project folder with:  python -m unittest
"""

import os
import tempfile
import unittest

from basket_system.settings import Settings, SettingsError


GOOD_FILE = """
[paths]
dataset = data/shop.csv
database = data/shop.db
exports = exports
log = logs/activity.log

[analysis]
starting_rows = 10
link_minimum = 5
strong_lift = 1.5
related_steps = 2

[dataset]
date_format = %d-%m-%Y
"""


class TestSettings(unittest.TestCase):

    def setUp(self):
        """Make an empty folder for this test's settings file."""
        self.folder = tempfile.TemporaryDirectory()
        self.file_path = os.path.join(self.folder.name, "settings.ini")

    def tearDown(self):
        """Remove the folder and everything in it."""
        self.folder.cleanup()

    def write_file(self, text):
        """Write text as this test's settings file."""
        with open(self.file_path, "w") as file:
            file.write(text)

    def write_rows(self, value):
        """Write the good file with starting_rows set to value."""
        self.write_file(GOOD_FILE.replace("starting_rows = 10",
                                          "starting_rows = " + value))

    # A good file

    def test_good_file_gives_numbers(self):
        self.write_file(GOOD_FILE)
        settings = Settings(self.file_path)
        self.assertEqual(settings.starting_rows, 10)
        self.assertEqual(settings.link_minimum, 5)
        self.assertEqual(settings.strong_lift, 1.5)
        self.assertEqual(settings.related_steps, 2)

    def test_good_file_gives_date_format(self):
        self.write_file(GOOD_FILE)
        settings = Settings(self.file_path)
        self.assertEqual(settings.date_format, "%d-%m-%Y")

    def test_paths_are_inside_the_settings_folder(self):
        self.write_file(GOOD_FILE)
        settings = Settings(self.file_path)
        real_folder = os.path.dirname(os.path.abspath(self.file_path))
        self.assertEqual(
            settings.dataset_path, os.path.join(real_folder, "data/shop.csv")
        )
        self.assertEqual(
            settings.database_path, os.path.join(real_folder, "data/shop.db")
        )
        self.assertEqual(
            settings.exports_folder, os.path.join(real_folder, "exports")
        )
        self.assertEqual(
            settings.log_path, os.path.join(real_folder, "logs/activity.log")
        )

    def test_values_cannot_be_changed(self):
        self.write_file(GOOD_FILE)
        settings = Settings(self.file_path)
        with self.assertRaises(AttributeError):
            settings.starting_rows = 99

    # A missing or broken file

    def test_missing_file(self):
        with self.assertRaises(SettingsError):
            Settings(os.path.join(self.folder.name, "not_there.ini"))

    def test_file_that_is_not_a_settings_file(self):
        self.write_file("this is not a settings file")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_file_that_is_not_text(self):
        with open(self.file_path, "wb") as file:
            file.write(b"\xff\xfe\x00\x81\x82")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_missing_section(self):
        section = "[dataset]\ndate_format = %d-%m-%Y"
        self.write_file(GOOD_FILE.replace(section, ""))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_missing_value(self):
        self.write_file(GOOD_FILE.replace("starting_rows = 10", ""))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_empty_value(self):
        self.write_file(
            GOOD_FILE.replace("dataset = data/shop.csv", "dataset =")
        )
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_message_names_the_bad_value(self):
        self.write_file(
            GOOD_FILE.replace("starting_rows = 10", "starting_rows = lots")
        )
        with self.assertRaises(SettingsError) as caught:
            Settings(self.file_path)
        self.assertTrue("starting_rows" in str(caught.exception))

    # Numbers: bad types and boundary values

    def test_number_written_as_words(self):
        self.write_rows("ten")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_number_with_decimal_point(self):
        self.write_rows("2.5")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_negative_number(self):
        self.write_rows("-1")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_zero_is_refused(self):
        self.write_rows("0")
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_one_is_accepted(self):
        self.write_rows("1")
        settings = Settings(self.file_path)
        self.assertEqual(settings.starting_rows, 1)

    def test_each_number_is_checked(self):
        for name in ["link_minimum = 5", "related_steps = 2"]:
            bad = name.split(" = ")[0] + " = 0"
            self.write_file(GOOD_FILE.replace(name, bad))
            with self.assertRaises(SettingsError):
                Settings(self.file_path)

    # The most rows a list starts with: 20 | 21

    def test_twenty_starting_rows_is_accepted(self):
        self.write_file(
            GOOD_FILE.replace("starting_rows = 10", "starting_rows = 20")
        )
        self.assertEqual(Settings(self.file_path).starting_rows, 20)

    def test_twenty_one_starting_rows_is_refused(self):
        self.write_file(
            GOOD_FILE.replace("starting_rows = 10", "starting_rows = 21")
        )
        with self.assertRaises(SettingsError) as caught:
            Settings(self.file_path)
        self.assertTrue("starting_rows" in str(caught.exception))

    # The strong lift may have a decimal point, and must be above zero

    def test_strong_lift_whole_number_is_accepted(self):
        self.write_file(GOOD_FILE.replace("strong_lift = 1.5",
                                          "strong_lift = 2"))
        self.assertEqual(Settings(self.file_path).strong_lift, 2.0)

    def test_strong_lift_bad_values_are_refused(self):
        for bad in ["0", "-1.5", "high", "0.0"]:
            self.write_file(GOOD_FILE.replace("strong_lift = 1.5",
                                              "strong_lift = " + bad))
            with self.assertRaises(SettingsError) as caught:
                Settings(self.file_path)
            self.assertTrue("strong_lift" in str(caught.exception), bad)

    def test_small_strong_lift_is_accepted(self):
        self.write_file(GOOD_FILE.replace("strong_lift = 1.5",
                                          "strong_lift = 0.1"))
        self.assertEqual(Settings(self.file_path).strong_lift, 0.1)

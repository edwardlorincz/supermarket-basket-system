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
top_items = 10
recommendations = 5
strong_link_cutoff = 20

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

    # A good file

    def test_good_file_gives_numbers(self):
        self.write_file(GOOD_FILE)
        settings = Settings(self.file_path)
        self.assertEqual(settings.top_items, 10)
        self.assertEqual(settings.recommendations, 5)
        self.assertEqual(settings.strong_link_cutoff, 20)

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
            settings.top_items = 99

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
        self.write_file(GOOD_FILE.replace("top_items = 10", ""))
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
            GOOD_FILE.replace("top_items = 10", "top_items = lots")
        )
        with self.assertRaises(SettingsError) as caught:
            Settings(self.file_path)
        self.assertTrue("top_items" in str(caught.exception))

    # Numbers: bad types and boundary values

    def test_number_written_as_words(self):
        self.write_file(GOOD_FILE.replace("top_items = 10", "top_items = ten"))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_number_with_decimal_point(self):
        self.write_file(GOOD_FILE.replace("top_items = 10", "top_items = 2.5"))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_negative_number(self):
        self.write_file(GOOD_FILE.replace("top_items = 10", "top_items = -1"))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_zero_is_refused(self):
        self.write_file(GOOD_FILE.replace("top_items = 10", "top_items = 0"))
        with self.assertRaises(SettingsError):
            Settings(self.file_path)

    def test_one_is_accepted(self):
        self.write_file(GOOD_FILE.replace("top_items = 10", "top_items = 1"))
        settings = Settings(self.file_path)
        self.assertEqual(settings.top_items, 1)

    def test_each_number_is_checked(self):
        for name in ["recommendations = 5", "strong_link_cutoff = 20"]:
            bad = name.split(" = ")[0] + " = 0"
            self.write_file(GOOD_FILE.replace(name, bad))
            with self.assertRaises(SettingsError):
                Settings(self.file_path)

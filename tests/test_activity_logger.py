"""Tests for the ActivityLogger class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway log file in a temporary folder.
"""

import os
import tempfile
import unittest
from datetime import datetime

from basket_system.activity_logger import (
    ActivityLogger,
    ActivityLoggerError,
)
from basket_system.basket_repository import BasketRepository


def at(text):
    """Return the date and time written in text, such as 18:05:40."""
    return datetime.strptime("2026-11-29 " + text, "%Y-%m-%d %H:%M:%S")


class ActivityLoggerTestCase(unittest.TestCase):
    """Gives each test a temporary folder and a logger."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "activity.log")
        self.logger = ActivityLogger(self.path)

    def tearDown(self):
        self.folder.cleanup()

    def lines(self):
        """Return the lines of the log file, without their line breaks."""
        with open(self.path, encoding="utf-8") as file:
            return file.read().splitlines()


class TestLog(ActivityLoggerTestCase):

    def test_a_line_has_time_action_and_detail(self):
        self.logger.log(
            "Basket added", "2552_2015-03-14 with 2 items", at("18:05:40")
        )
        self.assertEqual(self.lines(), [
            "2026-11-29 18:05:40 | Basket added | "
            "2552_2015-03-14 with 2 items",
        ])

    def test_new_lines_go_at_the_end(self):
        self.logger.log("Dataset loaded", "first", at("18:00:00"))
        self.logger.log("Basket added", "second", at("18:05:00"))
        self.logger.log("Basket deleted", "third", at("18:09:00"))
        lines = self.lines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].endswith("first"))
        self.assertTrue(lines[2].endswith("third"))

    def test_a_second_logger_adds_to_the_same_file(self):
        # As if the program were closed and started again.
        self.logger.log("Dataset loaded", "first", at("18:00:00"))
        ActivityLogger(self.path).log("Basket added", "second")
        self.assertEqual(len(self.lines()), 2)

    def test_real_time_is_used_when_none_is_given(self):
        before = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.logger.log("Basket added", "now")
        after = datetime.now().strftime("%Y-%m-%d %H:%M")
        written = self.lines()[0][:16]
        self.assertTrue(written == before or written == after)

    def test_missing_folder_is_created(self):
        path = os.path.join(self.folder.name, "logs", "deeper", "a.log")
        ActivityLogger(path).log("Dataset loaded", "first")
        self.assertTrue(os.path.exists(path))

    def test_line_break_in_the_detail_stays_on_one_line(self):
        self.logger.log("SQL query run", "SELECT name\nFROM   items")
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("SELECT name FROM items"))

    def test_bar_in_the_detail_is_kept(self):
        self.logger.log("SQL query run", "a | b", at("18:14:30"))
        self.assertEqual(
            self.lines(), ["2026-11-29 18:14:30 | SQL query run | a | b"]
        )

    def test_path_that_is_a_folder_is_refused(self):
        logger = ActivityLogger(self.folder.name)
        with self.assertRaises(ActivityLoggerError):
            logger.log("Dataset loaded", "first")


class TestNotify(ActivityLoggerTestCase):

    def test_an_announced_change_is_logged(self):
        self.logger.notify(None, "Basket deleted", "1808_2014-11-29")
        line = self.lines()[0]
        self.assertTrue(line.endswith("Basket deleted | 1808_2014-11-29"))


class TestLastTime(ActivityLoggerTestCase):

    LOADS = [ActivityLogger.DATASET_LOADED, ActivityLogger.DATABASE_RESET]

    def test_none_when_there_is_no_log(self):
        self.assertTrue(self.logger.last_time(self.LOADS) is None)

    def test_none_when_the_action_never_happened(self):
        self.logger.log("Basket added", "one", at("18:05:00"))
        self.assertTrue(self.logger.last_time(self.LOADS) is None)

    def test_time_of_the_only_load(self):
        self.logger.log(ActivityLogger.DATASET_LOADED, "x", at("18:02:11"))
        self.assertEqual(self.logger.last_time(self.LOADS), at("18:02:11"))

    def test_newest_of_several_loads_and_resets(self):
        self.logger.log(ActivityLogger.DATASET_LOADED, "x", at("18:02:11"))
        self.logger.log(ActivityLogger.DATABASE_RESET, "x", at("19:30:00"))
        self.logger.log("Basket added", "one", at("19:45:00"))
        self.assertEqual(self.logger.last_time(self.LOADS), at("19:30:00"))

    def test_a_failed_load_does_not_count_as_a_load(self):
        self.logger.log(ActivityLogger.DATASET_LOADED, "x", at("18:02:11"))
        self.logger.log(ActivityLogger.LOAD_FAILED, "x", at("19:30:00"))
        self.assertEqual(self.logger.last_time(self.LOADS), at("18:02:11"))

    def test_lines_that_are_not_ours_are_passed_over(self):
        self.logger.log(ActivityLogger.DATASET_LOADED, "x", at("18:02:11"))
        with open(self.path, "a", encoding="utf-8") as file:
            file.write("someone typed this by hand\n")
            file.write("not a time | Dataset loaded | x\n")
            file.write("\n")
        self.assertEqual(self.logger.last_time(self.LOADS), at("18:02:11"))

    def test_log_that_is_not_text_is_refused(self):
        with open(self.path, "wb") as file:
            file.write(b"\xff\xfe\x00\x81")
        with self.assertRaises(ActivityLoggerError):
            self.logger.last_time(self.LOADS)


class TestEntries(ActivityLoggerTestCase):

    def test_empty_when_there_is_no_log(self):
        self.assertEqual(self.logger.entries(), [])

    def test_each_line_is_split_into_its_three_parts(self):
        self.logger.log("Basket added", "2552_2015-03-14 with 2 items",
                        at("18:05:40"))
        self.assertEqual(self.logger.entries(), [{
            "when": at("18:05:40"),
            "action": "Basket added",
            "detail": "2552_2015-03-14 with 2 items",
        }])

    def test_newest_comes_first(self):
        self.logger.log("Dataset loaded", "first", at("18:00:00"))
        self.logger.log("Basket added", "second", at("18:05:00"))
        self.logger.log("Exported", "third", at("18:09:00"))
        details = []
        for entry in self.logger.entries():
            details.append(entry["detail"])
        self.assertEqual(details, ["third", "second", "first"])

    def test_only_the_actions_asked_for(self):
        self.logger.log("Dataset loaded", "first", at("18:00:00"))
        self.logger.log("Basket added", "second", at("18:05:00"))
        self.logger.log("Basket deleted", "third", at("18:09:00"))
        entries = self.logger.entries(["Basket added", "Basket deleted"])
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0]["detail"], "third")

    def test_a_bar_in_the_detail_stays_in_the_detail(self):
        self.logger.log("SQL query run", "a | b", at("18:14:30"))
        self.assertEqual(self.logger.entries()[0]["detail"], "a | b")

    def test_lines_that_are_not_ours_are_passed_over(self):
        self.logger.log("Exported", "totals.csv", at("18:02:11"))
        with open(self.path, "a", encoding="utf-8") as file:
            file.write("someone typed this by hand\n")
            file.write("not a time | Dataset loaded | x\n")
            file.write("\n")
        entries = self.logger.entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["detail"], "totals.csv")

    def test_log_that_is_not_text_is_refused(self):
        with open(self.path, "wb") as file:
            file.write(b"\xff\xfe\x00\x81")
        with self.assertRaises(ActivityLoggerError):
            self.logger.entries()


class TestKinds(unittest.TestCase):

    def test_four_kinds_in_order(self):
        self.assertEqual(list(ActivityLogger.KINDS), [
            "Changes to baskets", "Downloads", "SQL queries",
            "Loads and resets",
        ])

    def test_every_action_belongs_to_exactly_one_kind(self):
        actions = [
            BasketRepository.BASKET_ADDED, BasketRepository.BASKET_UPDATED,
            BasketRepository.BASKET_DELETED, ActivityLogger.EXPORTED,
            ActivityLogger.SQL_RUN, ActivityLogger.DATASET_LOADED,
            ActivityLogger.DATABASE_RESET, ActivityLogger.LOAD_FAILED,
        ]
        for action in actions:
            found = 0
            for kind in ActivityLogger.KINDS:
                if action in ActivityLogger.KINDS[kind]:
                    found = found + 1
            self.assertEqual(found, 1, action)

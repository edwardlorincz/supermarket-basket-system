"""Tests for the timing script's copies of the data (timing.py).

Run from the Project folder with:  python -m unittest

Experiment 4 times searches on the data copied 1, 2, 4 and 8 times.
Its result only means something if each copy is a separate store, so a
search for one member, date or item finds the same baskets at every
size. These tests check that the copies are made that way.
"""

import unittest
from datetime import datetime

from timing import MEMBERS_PER_COPY, YEARS_PER_COPY, copied_records


def record(member_number, date, item):
    """Return one clean record, shaped as DataCleaner gives it."""
    return {"member_number": member_number, "date": date, "item": item,
            "quantity": 2}


RECORDS = [
    record(1808, "2015-07-21", "whole milk"),
    record(2552, "2016-02-29", "soda"),
]


class TestCopiedRecords(unittest.TestCase):

    def test_one_copy_is_the_records_as_they_are(self):
        self.assertEqual(copied_records(RECORDS, 1), RECORDS)

    def test_each_copy_adds_every_record_once(self):
        for copies in [1, 2, 4, 8]:
            self.assertEqual(len(copied_records(RECORDS, copies)),
                             len(RECORDS) * copies)

    def test_a_later_copy_is_a_separate_store(self):
        second = copied_records(RECORDS, 2)[2]
        self.assertEqual(second, {
            "member_number": 1808 + MEMBERS_PER_COPY,
            "date": str(2015 + YEARS_PER_COPY) + "-07-21",
            "item": "whole milk 2",
            "quantity": 2,
        })

    def test_one_member_date_and_item_is_found_once_at_every_size(self):
        for copies in [1, 2, 4, 8]:
            found = 0
            for line in copied_records(RECORDS, copies):
                if (line["member_number"] == 1808
                        and line["date"] == "2015-07-21"
                        and line["item"] == "whole milk"):
                    found = found + 1
            self.assertEqual(found, 1, copies)

    def test_every_date_is_still_real_including_a_leap_day(self):
        for line in copied_records(RECORDS, 8):
            # strptime refuses a day that does not exist.
            datetime.strptime(line["date"], "%Y-%m-%d")
        dates = []
        for line in copied_records(RECORDS, 3):
            if line["item"].startswith("soda"):
                dates.append(line["date"])
        self.assertEqual(dates, ["2016-02-29", "2020-02-29", "2024-02-29"])

    def test_the_records_given_are_not_changed(self):
        before = []
        for line in RECORDS:
            before.append(dict(line))
        copied_records(RECORDS, 4)
        self.assertEqual(RECORDS, before)

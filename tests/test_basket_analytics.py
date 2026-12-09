"""Tests for the BasketAnalytics class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder,
filled with the small set of baskets described in
test_basket_repository (SUMMARY_RECORDS), so every number can be
checked by hand.
"""

import os
import tempfile
import unittest

from basket_system.basket_analytics import (
    BasketAnalytics,
    BasketAnalyticsError,
)
from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings
from basket_system.statistics_queries import StatisticsQueries
from tests.test_basket_repository import SUMMARY_RECORDS


class AnalyticsTestCase(unittest.TestCase):
    """Gives each test a throwaway database with the summary baskets."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        )
        self.repository = BasketRepository(manager)
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.analytics = BasketAnalytics(StatisticsQueries(manager),
                                         InputValidator())

    def tearDown(self):
        DatabaseManager.forget_instance()
        self.folder.cleanup()


class TestFilterTotals(AnalyticsTestCase):

    # "records" counts every item bought, a repeat again (the quantities
    # added up); "basket_lines" counts one line per item in a basket
    # (build log entries 174 and 175).

    def test_totals_with_no_filter(self):
        # 16 lines in 8 baskets, from 5 members, holding 5 items. The
        # quantities add up to 23: 2 + 3 + 2 + 4 for the four lines
        # above 1, and 1 for each of the other 12.
        self.assertEqual(self.analytics.filter_totals(Filter()),
                         {"records": 23, "basket_lines": 16, "members": 5,
                          "items": 5, "baskets": 8})

    def test_totals_follow_the_filter(self):
        # Butter is in member 4000's and member 5000's baskets.
        # 4000's basket (3 lines: bread 1, eggs 1, butter 2) and 5000's
        # (1 line: butter 4), so 8 records; 3 items in them.
        self.assertEqual(self.analytics.filter_totals(Filter(item="butter")),
                         {"records": 8, "basket_lines": 4, "members": 2,
                          "items": 3, "baskets": 2})

    def test_totals_when_nothing_passes(self):
        self.assertEqual(
            self.analytics.filter_totals(Filter(member_number=9999)),
            {"records": 0, "basket_lines": 0, "members": 0, "items": 0,
             "baskets": 0},
        )

    def test_real_dataset_records_match_the_file(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        self.repository.replace_all_baskets(cleaner.clean(rows))
        totals = self.analytics.filter_totals(Filter())
        # Every row in the file, and the lines left once the 759
        # repeated rows became quantities.
        self.assertEqual(totals["records"], 38765)
        self.assertEqual(totals["records"], cleaner.rows_received)
        self.assertEqual(totals["basket_lines"], 38006)


class TestMembers(AnalyticsTestCase):

    def test_most_active_members(self):
        members = self.analytics.most_active_members(Filter(), 2)
        self.assertEqual(members, [
            {"member_number": 1000, "baskets": 3, "items_bought": 8},
            {"member_number": 2000, "baskets": 2, "items_bought": 6},
        ])

    # Boundary values for the list length: 0 | 1 and 20 | 21

    def test_list_length_of_zero_is_refused(self):
        with self.assertRaises(BasketAnalyticsError):
            self.analytics.most_active_members(Filter(), 0)

    def test_list_length_of_one_is_allowed(self):
        self.assertEqual(
            len(self.analytics.most_active_members(Filter(), 1)), 1
        )

    def test_list_length_of_twenty_is_allowed(self):
        # Only five members exist, so all five come back.
        self.assertEqual(
            len(self.analytics.most_active_members(Filter(), 20)), 5
        )

    def test_list_length_of_twenty_one_is_refused(self):
        with self.assertRaises(BasketAnalyticsError):
            self.analytics.most_active_members(Filter(), 21)

    def test_minus_one_is_refused_and_does_not_give_every_row(self):
        with self.assertRaises(BasketAnalyticsError) as caught:
            self.analytics.most_active_members(Filter(), -1)
        self.assertTrue("-1" in str(caught.exception))


class TestRepeatPurchases(AnalyticsTestCase):

    def test_repeat_purchases_with_the_number_of_members(self):
        self.assertEqual(self.analytics.repeat_purchases(Filter(), 20), {
            "members": 5,
            "members_with_repeats": 2,
            "items": [
                {"item": "bread", "members": 2},
                {"item": "soda", "members": 1},
                {"item": "whole milk", "members": 1},
            ],
        })

    def test_repeat_purchases_follow_the_filter(self):
        repeats = self.analytics.repeat_purchases(
            Filter(member_number=1000), 1
        )
        self.assertEqual(repeats["members"], 1)
        self.assertEqual(repeats["members_with_repeats"], 1)
        self.assertEqual(repeats["items"],
                         [{"item": "bread", "members": 1}])

    def test_repeat_purchases_check_the_list_length(self):
        with self.assertRaises(BasketAnalyticsError):
            self.analytics.repeat_purchases(Filter(), 21)


class TestBasketsWithAny(AnalyticsTestCase):

    def test_it_asks_the_statistics_queries(self):
        self.assertEqual(
            self.analytics.baskets_with_any(Filter(), ["bread", "eggs"]), 7)


class TestActivity(AnalyticsTestCase):

    def test_by_day_lists_the_days_with_baskets(self):
        days = self.analytics.activity(Filter(), BasketAnalytics.DAY)
        self.assertEqual(days[0], {"date": "2014-12-31", "baskets": 1})
        self.assertEqual(len(days), 5)

    def test_by_month_adds_up_the_days(self):
        self.assertEqual(
            self.analytics.activity(Filter(), BasketAnalytics.MONTH), [
                {"month": "2014-12", "baskets": 1},
                {"month": "2015-01", "baskets": 2},
                {"month": "2015-02", "baskets": 2},
                {"month": "2015-03", "baskets": 3},
            ])

    def test_empty_month_across_the_year_end_is_shown_as_zero(self):
        # Eggs were bought in December 2014, February and March 2015.
        self.assertEqual(
            self.analytics.activity(Filter(item="eggs"),
                                    BasketAnalytics.MONTH), [
                {"month": "2014-12", "baskets": 1},
                {"month": "2015-01", "baskets": 0},
                {"month": "2015-02", "baskets": 1},
                {"month": "2015-03", "baskets": 1},
            ])

    def test_one_month_only(self):
        self.assertEqual(
            self.analytics.activity(Filter(year=2014),
                                    BasketAnalytics.MONTH),
            [{"month": "2014-12", "baskets": 1}],
        )

    def test_no_baskets_give_no_days_and_no_months(self):
        nobody = Filter(member_number=9999)
        self.assertEqual(
            self.analytics.activity(nobody, BasketAnalytics.DAY), []
        )
        self.assertEqual(
            self.analytics.activity(nobody, BasketAnalytics.MONTH), []
        )

    def test_unknown_period_is_refused(self):
        with self.assertRaises(BasketAnalyticsError) as caught:
            self.analytics.activity(Filter(), "week")
        self.assertTrue('"week"' in str(caught.exception))


class TestBasketSizes(AnalyticsTestCase):

    def test_size_summary(self):
        # Sizes 1, 1, 2, 2, 2, 2, 3, 3: 16 items in 8 baskets.
        self.assertEqual(self.analytics.basket_size_summary(Filter()), {
            "smallest": 1,
            "largest": 3,
            "average": 2.0,
            "per_size": [
                {"size": 1, "baskets": 2, "share": 25.0},
                {"size": 2, "baskets": 4, "share": 50.0},
                {"size": 3, "baskets": 2, "share": 25.0},
            ],
        })

    def test_average_is_rounded_to_one_decimal_place(self):
        # Member 1000: sizes 2, 2 and 3 make 7 / 3 = 2.33...
        summary = self.analytics.basket_size_summary(
            Filter(member_number=1000)
        )
        self.assertEqual(summary["average"], 2.3)

    def test_one_basket(self):
        summary = self.analytics.basket_size_summary(
            Filter(member_number=4000)
        )
        self.assertEqual(
            [summary["smallest"], summary["largest"], summary["average"]],
            [3, 3, 3.0],
        )

    def test_no_baskets(self):
        self.assertEqual(
            self.analytics.basket_size_summary(Filter(member_number=9999)),
            {"smallest": None, "largest": None, "average": None,
             "per_size": []},
        )


class TestBasketsPerMember(AnalyticsTestCase):

    def test_members_per_number_of_baskets_with_share(self):
        self.assertEqual(self.analytics.baskets_per_member(Filter()), [
            {"baskets": 1, "members": 3, "share": 60.0},
            {"baskets": 2, "members": 1, "share": 20.0},
            {"baskets": 3, "members": 1, "share": 20.0},
        ])

    def test_one_member_with_one_basket(self):
        self.assertEqual(
            self.analytics.baskets_per_member(Filter(member_number=3000)),
            [{"baskets": 1, "members": 1, "share": 100.0}],
        )

    def test_no_baskets(self):
        self.assertEqual(
            self.analytics.baskets_per_member(Filter(member_number=9999)),
            [],
        )


class TestCompareYears(AnalyticsTestCase):

    def use(self, records):
        """Replace the baskets with records of (member, date, item)."""
        rows = []
        for member, date, item in records:
            rows.append({"member_number": member, "date": date,
                         "item": item, "quantity": 1})
        self.repository.replace_all_baskets(rows)

    def test_months_side_by_side_with_the_change(self):
        # March: 2 baskets in 2014, 1 in 2015, so down 50%.
        self.use([(1000, "2014-03-02", "soda"), (2000, "2014-03-09", "soda"),
                  (1000, "2015-03-05", "soda")])
        result = self.analytics.compare_years(Filter())
        self.assertEqual(result["years"], ["2014", "2015"])
        self.assertEqual(result["totals"], {"2014": 2, "2015": 1})
        # Only months with a basket are listed: March alone here.
        self.assertEqual(len(result["months"]), 1)
        march = result["months"][0]
        self.assertEqual(march, {"month": "March",
                                 "baskets": {"2014": 2, "2015": 1},
                                 "change": -50.0})

    def test_months_go_january_first(self):
        # The data runs December 2014 to March 2015.
        months = []
        for row in self.analytics.compare_years(Filter())["months"]:
            months.append(row["month"])
        self.assertEqual(months, ["January", "February", "March",
                                  "December"])

    def test_no_change_when_a_year_has_no_figure(self):
        # December has 2014 only; January has 2015 only.
        result = self.analytics.compare_years(Filter())
        self.assertEqual(result["months"][3],
                         {"month": "December", "baskets": {"2014": 1},
                          "change": None})
        self.assertEqual(result["months"][0]["change"], None)

    def test_a_month_with_no_basket_in_a_year_is_left_out(self):
        # 2014: March and May; 2015: April. April 2014 had no basket, so
        # 2014 is left out of April and there is no change to give.
        self.use([(1000, "2014-03-02", "soda"), (1000, "2014-05-02", "soda"),
                  (1000, "2015-04-02", "soda")])
        months = self.analytics.compare_years(Filter())["months"]
        self.assertEqual(months[1], {"month": "April",
                                     "baskets": {"2015": 1},
                                     "change": None})

    def test_a_year_with_no_basket_is_not_counted(self):
        # 2014 and 2026 only: the years between have no basket.
        self.use([(1000, "2014-03-02", "soda"), (1000, "2026-03-02", "soda")])
        result = self.analytics.compare_years(Filter())
        self.assertEqual(result["years"], ["2014", "2026"])
        self.assertEqual(result["months"], [
            {"month": "March", "baskets": {"2014": 1, "2026": 1},
             "change": 0.0},
        ])

    def test_a_month_filter_keeps_only_that_month(self):
        self.use([(1000, "2014-07-02", "soda"), (1000, "2014-08-02", "soda"),
                  (1000, "2015-07-02", "soda")])
        months = self.analytics.activity(Filter(month=7),
                                         BasketAnalytics.MONTH)
        self.assertEqual(months, [{"month": "2014-07", "baskets": 1},
                                  {"month": "2015-07", "baskets": 1}])

    def test_percent_change_in_words(self):
        self.assertEqual(self.analytics.percent_change_text(8, 7),
                         "12.5% fewer")
        self.assertEqual(self.analytics.percent_change_text(100, 103),
                         "3.0% more")
        # One basket left of 7,981 is not shown as none.
        self.assertEqual(self.analytics.percent_change_text(7981, 1),
                         "over 99.9% fewer")
        self.assertEqual(self.analytics.percent_change_text(5, 0),
                         "100.0% fewer")

    def test_one_year_only(self):
        result = self.analytics.compare_years(Filter(year=2015))
        self.assertEqual(result["years"], ["2015"])
        for row in result["months"]:
            self.assertEqual(row["change"], None)

    def test_no_baskets(self):
        self.assertEqual(
            self.analytics.compare_years(Filter(member_number=9999)),
            {"years": [], "totals": {}, "months": []},
        )

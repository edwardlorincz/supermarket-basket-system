"""Tests for QueryBuilder, the SQL page's "Build a query" panel.

Run from the Project folder with:  python -m unittest

Each built query is run on the small set of baskets described in
test_basket_repository (SUMMARY_RECORDS), so the tests check what the
query gives, not only how it is written:
    8 baskets from 5 members; bread in 5, eggs 3, soda 3, whole milk 3,
    butter 2; one basket in 2014 (member 3000, eggs).
"""

import unittest

from basket_system.input_validator import InputValidator
from basket_system.query_builder import QueryBuilder, QueryBuilderError
from tests.test_basket_repository import RepositoryTestCase, SUMMARY_RECORDS


class BuilderTestCase(RepositoryTestCase):
    """Gives each test a builder and the summary baskets."""

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.builder = QueryBuilder(InputValidator())

    def run_built(self, count="Baskets", group="Item", only="Everything",
                  value=None, sort="Highest first", rows=10):
        """Build a query from the choices, run it, return its rows."""
        query = self.builder.build(count, group, only, value, sort, rows)
        return self.repository.run_select(query)["rows"]


class TestBuiltQueries(BuilderTestCase):

    def test_baskets_for_each_item_highest_first(self):
        self.assertEqual(self.run_built(rows=3), [
            ("bread", 5), ("eggs", 3), ("soda", 3)])

    def test_ties_are_in_the_column_s_order(self):
        rows = self.run_built()
        self.assertEqual(rows[1:4], [("eggs", 3), ("soda", 3),
                                     ("whole milk", 3)])

    def test_lowest_first_and_in_order(self):
        self.assertEqual(self.run_built(sort="Lowest first", rows=1),
                         [("butter", 2)])
        self.assertEqual(self.run_built(sort="In order", rows=2),
                         [("bread", 5), ("butter", 2)])

    def test_items_bought_adds_the_quantities(self):
        # whole milk: 2 + 1 + 1.
        rows = self.run_built(count="Items bought", only="One item",
                              value="whole milk")
        self.assertEqual(rows[0], ("whole milk", 4))

    def test_the_summary_says_one_item_is_counted_alone(self):
        # Only the item's own rows are kept, so the sentence must not
        # say "in baskets with" it.
        text = self.builder.summary("Items bought", "Member", "One item",
                                    "artif. sweetener", "Highest first", 10)
        self.assertEqual(text, "Counts items bought for each member, only "
                         "for artif. sweetener, highest first, top 10.")

    def test_members_for_each_item(self):
        rows = self.run_built(count="Members", only="One item",
                              value="bread")
        self.assertEqual(rows[0], ("bread", 3))

    def test_one_member_and_one_year(self):
        self.assertEqual(self.run_built(group="Total only", only="One member",
                                        value="1000"), [(3,)])
        self.assertEqual(self.run_built(group="Day", only="One year",
                                        value="2014"),
                         [("2014-12-31", 1)])

    def test_a_total_has_no_group_order_or_limit(self):
        query = self.builder.build("Baskets", "Total only", "Everything",
                                   None, "Highest first", 10)
        for word in ["GROUP BY", "ORDER BY", "LIMIT"]:
            self.assertFalse(word in query, word)
        self.assertEqual(self.run_built(group="Total only"), [(8,)])

    def test_a_name_with_a_quote_is_written_safely(self):
        query = self.builder.build("Baskets", "Item", "One item",
                                   "o'brien's tea", "Highest first", 10)
        self.assertTrue("'o''brien''s tea'" in query)
        self.assertEqual(self.repository.run_select(query)["rows"], [])

    def test_the_query_only_reads(self):
        query = self.builder.build("Baskets", "Day", "Everything", None,
                                   "In order", 10)
        self.assertIsNone(InputValidator().check_select_query(query))


class TestChecks(BuilderTestCase):

    def test_members_for_each_member_is_refused(self):
        with self.assertRaises(QueryBuilderError):
            self.builder.build("Members", "Member", "Everything", None,
                               "Highest first", 10)

    def test_missing_and_wrong_values_are_refused(self):
        for only, value in [("One item", ""), ("One member", "12a"),
                            ("One member", "999"), ("One year", "15")]:
            self.assertIsNotNone(
                self.builder.check("Baskets", "Item", only, value, 10),
                (only, value))

    def test_rows_from_1_to_10000(self):
        for rows, valid in [(0, False), (1, True), (10000, True),
                            (10001, False)]:
            reason = self.builder.check("Baskets", "Item", "Everything",
                                        None, rows)
            self.assertEqual(reason is None, valid, rows)

    def test_unknown_choices_are_refused(self):
        self.assertIsNotNone(self.builder.check("Prices", "Item",
                                                "Everything", None, 10))


class TestSummary(BuilderTestCase):

    def test_summary_in_plain_words(self):
        self.assertEqual(
            self.builder.summary("Baskets", "Item", "Everything", None,
                                 "Highest first", 10),
            "Counts baskets for each item, highest first, top 10.")
        self.assertEqual(
            self.builder.summary("Items bought", "Day", "One member", "1808",
                                 "In order", 10),
            "Counts items bought for each day, only for member 1808, "
            "by date.")
        self.assertEqual(
            self.builder.summary("Members", "Total only", "One year",
                                 "2015", "Highest first", 10),
            "Counts members in total, only in 2015.")

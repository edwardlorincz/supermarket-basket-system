"""Tests for the Filter class.

Run from the Project folder with:  python -m unittest

These tests check the SQL text and values a Filter produces. That the
SQL picks the right baskets is tested with the BasketRepository.
"""

import unittest

from basket_system.filter import Filter


class TestIsEmpty(unittest.TestCase):

    def test_new_filter_is_empty(self):
        self.assertTrue(Filter().is_empty())

    def test_any_one_choice_makes_it_not_empty(self):
        filters = [
            Filter(member_number=2552),
            Filter(item="whole milk"),
            Filter(date_from="2015-01-01"),
            Filter(date_to="2015-12-30"),
            Filter(month=7),
            Filter(year=2015),
            Filter(smallest_basket=3),
            Filter(largest_basket=5),
        ]
        for one_filter in filters:
            self.assertFalse(one_filter.is_empty(), one_filter.describe())


class TestWhereClause(unittest.TestCase):

    def test_nothing_set_gives_no_sql(self):
        self.assertEqual(Filter().where_clause(), ("", []))

    def test_member_number(self):
        sql, values = Filter(member_number=2552).where_clause()
        self.assertEqual(sql, "WHERE transactions.member_number = ?")
        self.assertEqual(values, [2552])

    def test_date_range_includes_both_ends(self):
        one_filter = Filter(date_from="2015-01-01", date_to="2015-03-31")
        sql, values = one_filter.where_clause()
        self.assertEqual(
            sql, "WHERE transactions.date >= ? AND transactions.date <= ?"
        )
        self.assertEqual(values, ["2015-01-01", "2015-03-31"])

    def test_only_one_end_of_the_date_range(self):
        sql, values = Filter(date_to="2015-03-31").where_clause()
        self.assertEqual(sql, "WHERE transactions.date <= ?")
        self.assertEqual(values, ["2015-03-31"])

    def test_year_matches_the_start_of_the_date(self):
        sql, values = Filter(year=2015).where_clause()
        self.assertEqual(sql, "WHERE transactions.date LIKE ?")
        self.assertEqual(values, ["2015-%"])

    # Boundary values for month: 1 | 9 | 10 | 12

    def test_month_is_written_with_two_digits(self):
        self.assertEqual(Filter(month=1).where_clause()[1], ["%-01-%"])
        self.assertEqual(Filter(month=9).where_clause()[1], ["%-09-%"])
        self.assertEqual(Filter(month=10).where_clause()[1], ["%-10-%"])
        self.assertEqual(Filter(month=12).where_clause()[1], ["%-12-%"])

    def test_several_choices_are_joined_with_and(self):
        one_filter = Filter(member_number=2552, month=7, year=2015)
        sql, values = one_filter.where_clause()
        self.assertEqual(
            sql,
            "WHERE transactions.member_number = ? "
            "AND transactions.date LIKE ? AND transactions.date LIKE ?",
        )
        self.assertEqual(values, [2552, "2015-%", "%-07-%"])

    def test_item_and_size_are_not_in_the_where_clause(self):
        one_filter = Filter(item="whole milk", smallest_basket=3)
        self.assertEqual(one_filter.where_clause(), ("", []))

    def test_typed_text_is_passed_as_a_value_never_as_sql(self):
        attack = "2015-01-01'; DROP TABLE transactions; --"
        sql, values = Filter(date_from=attack).where_clause()
        self.assertEqual(sql, "WHERE transactions.date >= ?")
        self.assertEqual(values, [attack])


class TestHavingClause(unittest.TestCase):

    def test_nothing_set_gives_no_sql(self):
        self.assertEqual(Filter().having_clause(), ("", []))

    def test_the_item_is_not_in_the_having_clause(self):
        self.assertEqual(Filter(item="whole milk").having_clause(),
                         ("", []))

    def test_smallest_and_largest_basket(self):
        one_filter = Filter(smallest_basket=3, largest_basket=5)
        sql, values = one_filter.having_clause()
        self.assertEqual(sql, "HAVING COUNT(*) >= ? AND COUNT(*) <= ?")
        self.assertEqual(values, [3, 5])

    def test_only_the_largest_basket(self):
        sql, values = Filter(largest_basket=2).having_clause()
        self.assertEqual(sql, "HAVING COUNT(*) <= ?")
        self.assertEqual(values, [2])

    def test_member_and_dates_are_not_in_the_having_clause(self):
        one_filter = Filter(member_number=2552, year=2015)
        self.assertEqual(one_filter.having_clause(), ("", []))

    def test_item_name_is_passed_as_a_value_never_as_sql(self):
        attack = "milk' OR '1'='1"
        sql, values = Filter(item=attack).item_join()
        self.assertFalse(attack in sql)
        self.assertEqual(values, [attack])


class TestItemJoin(unittest.TestCase):
    """The item filter is a sub query joined in the FROM part, so the
    item index can be used."""

    def test_no_item_gives_nothing(self):
        self.assertEqual(Filter(member_number=2552).item_join(), ("", []))

    def test_an_item_gives_the_sub_query_and_its_value(self):
        sql, values = Filter(item="whole milk").item_join()
        self.assertTrue(sql.startswith("INNER JOIN (SELECT "))
        self.assertTrue("WHERE items.name = ?" in sql)
        self.assertTrue(sql.endswith(
            "AS with_item ON with_item.transaction_id = transactions.id"))
        self.assertEqual(values, ["whole milk"])


class TestDescribe(unittest.TestCase):

    def test_nothing_set_is_empty_text(self):
        self.assertEqual(Filter().describe(), "")

    def test_each_choice_in_plain_english(self):
        one_filter = Filter(
            member_number=2552, item="whole milk",
            date_from="2015-01-01", date_to="2015-03-31",
            month=7, year=2015,
        )
        self.assertEqual(
            one_filter.describe(),
            "Member 2552 · Item: whole milk · From 2015-01-01 · "
            "To 2015-03-31 · Month: July · Year: 2015",
        )

    def test_month_names_at_both_ends_of_the_year(self):
        self.assertEqual(Filter(month=1).describe(), "Month: January")
        self.assertEqual(Filter(month=12).describe(), "Month: December")

    def test_basket_size_wording(self):
        both = Filter(smallest_basket=3, largest_basket=5)
        self.assertEqual(both.describe(), "Basket size: 3 to 5")
        one = Filter(smallest_basket=2, largest_basket=2)
        self.assertEqual(one.describe(), "Basket size: 2")
        self.assertEqual(
            Filter(smallest_basket=3).describe(), "Basket size: 3 or more"
        )
        self.assertEqual(
            Filter(largest_basket=5).describe(), "Basket size: 5 or fewer"
        )


class TestChoicesCanBeReadBack(unittest.TestCase):

    def test_every_choice_is_remembered(self):
        one_filter = Filter(
            member_number=2552, item="whole milk",
            date_from="2015-01-01", date_to="2015-03-31", month=7,
            year=2015, smallest_basket=3, largest_basket=5,
        )
        self.assertEqual(one_filter.member_number, 2552)
        self.assertEqual(one_filter.item, "whole milk")
        self.assertEqual(one_filter.date_from, "2015-01-01")
        self.assertEqual(one_filter.date_to, "2015-03-31")
        self.assertEqual(one_filter.month, 7)
        self.assertEqual(one_filter.year, 2015)
        self.assertEqual(one_filter.smallest_basket, 3)
        self.assertEqual(one_filter.largest_basket, 5)


# Every filter set at once, for the parts and without tests.
EVERYTHING = Filter(member_number=2552, item="whole milk",
                    date_from="2015-01-01", date_to="2015-06-30", month=3,
                    year=2015, smallest_basket=2, largest_basket=4)


class TestParts(unittest.TestCase):
    """parts() gives each applied filter on its own, for the chips on
    the Records and Statistics pages."""

    def test_no_filter_has_no_parts(self):
        self.assertEqual(Filter().parts(), [])

    def test_every_part_in_order(self):
        self.assertEqual(EVERYTHING.parts(), [
            ("member", "Member 2552"),
            ("item", "Item: whole milk"),
            ("from", "From 2015-01-01"),
            ("to", "To 2015-06-30"),
            ("month", "Month: March"),
            ("year", "Year: 2015"),
            ("size", "Basket size: 2 to 4"),
        ])

    def test_basket_size_is_one_part(self):
        self.assertEqual(Filter(smallest_basket=3).parts(),
                         [("size", "Basket size: 3 or more")])

    def test_describe_joins_the_parts(self):
        labels = []
        for name, label in EVERYTHING.parts():
            labels.append(label)
        self.assertEqual(EVERYTHING.describe(), " · ".join(labels))


class TestWithout(unittest.TestCase):
    """without(name) gives a new filter with one part taken away and
    every other part kept."""

    def test_each_part_can_be_taken_away(self):
        for name, label in EVERYTHING.parts():
            left = EVERYTHING.without(name)
            names = []
            for other, other_label in left.parts():
                names.append(other)
            self.assertFalse(name in names, name)
            self.assertEqual(len(names), 6, name)

    def test_taking_away_the_size_clears_both_ends(self):
        left = Filter(smallest_basket=2, largest_basket=4).without("size")
        self.assertTrue(left.is_empty())

    def test_the_original_is_not_changed(self):
        EVERYTHING.without("member")
        self.assertEqual(EVERYTHING.member_number, 2552)

    def test_the_last_part_taken_away_leaves_no_filter(self):
        self.assertTrue(Filter(year=2015).without("year").is_empty())

    def test_an_unknown_part_is_refused(self):
        with self.assertRaises(ValueError):
            Filter(year=2015).without("colour")
        # The two ends of the basket size are one part, "size".
        with self.assertRaises(ValueError):
            Filter(smallest_basket=2).without("smallest")

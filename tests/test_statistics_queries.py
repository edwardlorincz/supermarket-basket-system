"""Tests for the StatisticsQueries class and the BasketStore base class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder.
The baskets are the summary baskets described in test_basket_repository
(SUMMARY_RECORDS), loaded through a BasketRepository.
"""

from contextlib import closing

import basket_system.basket_repository
import basket_system.basket_store
from basket_system.basket_repository import BasketRepository
from basket_system.basket_store import BasketRepositoryError, BasketStore
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings
from basket_system.statistics_queries import StatisticsQueries
from tests.test_basket_repository import (
    SUMMARY_RECORDS,
    RepositoryTestCase,
)


class TestBasketStore(RepositoryTestCase):

    def test_both_classes_are_basket_stores(self):
        self.assertTrue(isinstance(self.repository, BasketStore))
        self.assertTrue(
            isinstance(StatisticsQueries(self.manager), BasketStore)
        )

    def test_both_classes_share_the_join(self):
        self.assertTrue(BasketStore.BASKET_LINES.startswith("FROM "))
        self.assertEqual(BasketRepository.BASKET_LINES,
                         BasketStore.BASKET_LINES)
        self.assertEqual(StatisticsQueries.BASKET_LINES,
                         BasketStore.BASKET_LINES)

    def test_read_gives_every_row(self):
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        store = BasketStore(self.manager)
        rows = store._read(
            "SELECT name FROM items WHERE name < ? ORDER BY name",
            ["c"], "The items could not be read",
        )
        self.assertEqual(rows, [("bread",), ("butter",)])

    def test_read_turns_a_database_failure_into_its_own_error(self):
        store = BasketStore(self.manager)
        with self.assertRaises(BasketRepositoryError) as caught:
            store._read("SELECT name FROM missing", [],
                        "The items could not be read")
        self.assertEqual(
            str(caught.exception),
            "The items could not be read: no such table: missing",
        )

    def test_the_error_is_the_same_class_from_either_module(self):
        self.assertTrue(
            basket_system.basket_repository.BasketRepositoryError
            is basket_system.basket_store.BasketRepositoryError
        )


class TestSummaries(RepositoryTestCase):

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.queries = StatisticsQueries(self.manager)

    def members(self, how_many, **choices):
        """Return (member, baskets, items bought) for the top members."""
        found = []
        for member in self.queries.member_activity(
            Filter(**choices), how_many
        ):
            found.append((member["member_number"], member["baskets"],
                          member["items_bought"]))
        return found

    def repeat_items(self, how_many, **choices):
        """Return (item, members) for the items most bought again."""
        repeats = self.queries.repeat_purchases(Filter(**choices),
                                                   how_many)
        found = []
        for item in repeats["items"]:
            found.append((item["item"], item["members"]))
        return found

    # Item counts

    def test_item_counts_in_name_order(self):
        self.assertEqual(self.queries.item_counts(Filter()), [
            {"item": "bread", "baskets": 5, "quantity": 5},
            {"item": "butter", "baskets": 2, "quantity": 6},
            {"item": "eggs", "baskets": 3, "quantity": 3},
            {"item": "soda", "baskets": 3, "quantity": 5},
            {"item": "whole milk", "baskets": 3, "quantity": 4},
        ])

    def test_item_counts_follow_the_filter(self):
        # Only 2014 is left: member 3000's basket of eggs.
        self.assertEqual(self.queries.item_counts(Filter(year=2014)),
                         [{"item": "eggs", "baskets": 1, "quantity": 1}])

    # Most active members

    def test_members_ordered_by_baskets_then_items_then_number(self):
        # 4000 and 5000 tie on 1 basket and 4 items, so member number
        # decides; 3000 also has 1 basket but fewer items.
        self.assertEqual(self.members(20), [
            (1000, 3, 8), (2000, 2, 6), (4000, 1, 4), (5000, 1, 4),
            (3000, 1, 1),
        ])

    def test_how_many_cuts_the_list(self):
        self.assertEqual(self.members(1), [(1000, 3, 8)])
        self.assertEqual(len(self.members(3)), 3)

    def test_items_bought_adds_up_the_quantities(self):
        self.assertEqual(self.members(1, member_number=5000),
                         [(5000, 1, 4)])

    def test_members_follow_the_filter(self):
        self.assertEqual(self.members(20, year=2014), [(3000, 1, 1)])

    def test_count_members(self):
        self.assertEqual(self.queries.count_members(Filter()), 5)
        self.assertEqual(
            self.queries.count_members(Filter(item="butter")), 2
        )

    # Repeat purchases

    def test_repeat_items_most_members_first_ties_in_name_order(self):
        self.assertEqual(self.repeat_items(20), [
            ("bread", 2), ("soda", 1), ("whole milk", 1),
        ])

    def test_a_member_with_two_repeats_is_counted_once(self):
        # 1000 repeats whole milk and bread; 2000 repeats soda and bread.
        repeats = self.queries.repeat_purchases(Filter(), 20)
        self.assertEqual(repeats["members_with_repeats"], 2)

    def test_repeat_items_cut_to_how_many(self):
        self.assertEqual(self.repeat_items(1), [("bread", 2)])

    def test_one_basket_with_an_item_is_not_a_repeat(self):
        # Only 2015-03 is left: nobody has two baskets in it with the
        # same item.
        repeats = self.queries.repeat_purchases(
            Filter(month=3), 20
        )
        self.assertEqual(repeats, {"members_with_repeats": 0, "items": []})

    def test_repeats_follow_the_filter(self):
        # Only member 2000 is left, who bought soda and bread again.
        self.assertEqual(self.repeat_items(20, member_number=2000),
                         [("bread", 1), ("soda", 1)])

    # Baskets per member

    def test_baskets_per_member_fewest_first(self):
        # 3000, 4000 and 5000 have 1 basket, 2000 has 2, 1000 has 3.
        self.assertEqual(self.queries.baskets_per_member(Filter()), [
            {"baskets": 1, "members": 3},
            {"baskets": 2, "members": 1},
            {"baskets": 3, "members": 1},
        ])

    def test_baskets_per_member_follow_the_filter(self):
        # Only 2015-03 is left: 1000, 2000 and 4000 have 1 basket each.
        self.assertEqual(
            self.queries.baskets_per_member(Filter(month=3)),
            [{"baskets": 1, "members": 3}],
        )

    # Baskets per day and basket sizes

    def test_baskets_per_day_earliest_first(self):
        self.assertEqual(self.queries.baskets_per_day(Filter()), [
            {"date": "2014-12-31", "baskets": 1},
            {"date": "2015-01-10", "baskets": 2},
            {"date": "2015-02-03", "baskets": 2},
            {"date": "2015-03-01", "baskets": 1},
            {"date": "2015-03-20", "baskets": 2},
        ])

    def test_baskets_per_day_follow_the_filter(self):
        self.assertEqual(
            self.queries.baskets_per_day(Filter(item="butter")), [
                {"date": "2015-02-03", "baskets": 1},
                {"date": "2015-03-20", "baskets": 1},
            ])

    def test_basket_sizes_smallest_first(self):
        self.assertEqual(self.queries.basket_sizes(Filter()), [
            {"size": 1, "baskets": 2},
            {"size": 2, "baskets": 4},
            {"size": 3, "baskets": 2},
        ])

    def test_size_counts_different_items_not_quantity(self):
        # 5000's basket holds butter x4: one item, so size 1.
        self.assertEqual(
            self.queries.basket_sizes(Filter(member_number=5000)),
            [{"size": 1, "baskets": 1}],
        )

    def test_item_filter_keeps_the_whole_basket_size(self):
        # 4000's basket is found through butter, but all 3 items count.
        self.assertEqual(
            self.queries.basket_sizes(
                Filter(item="butter", smallest_basket=2)
            ),
            [{"size": 3, "baskets": 1}],
        )

    # Nothing to summarise, and a damaged database

    def test_no_matching_baskets_give_empty_summaries(self):
        nobody = Filter(member_number=9999)
        self.assertEqual(self.queries.member_activity(nobody, 10), [])
        self.assertEqual(self.queries.count_members(nobody), 0)
        self.assertEqual(self.queries.repeat_purchases(nobody, 10),
                         {"members_with_repeats": 0, "items": []})
        self.assertEqual(self.queries.baskets_per_day(nobody), [])
        self.assertEqual(self.queries.basket_sizes(nobody), [])
        self.assertEqual(self.queries.item_counts(nobody), [])
        self.assertEqual(self.queries.baskets_per_member(nobody), [])

    def test_summaries_are_refused_when_the_database_is_damaged(self):
        with closing(self.manager.connect()) as con:
            con.execute("DROP TABLE basket_items")
        with self.assertRaises(BasketRepositoryError) as caught:
            self.queries.basket_sizes(Filter())
        self.assertTrue(
            str(caught.exception).startswith("The basket sizes could not")
        )

    def test_real_dataset_summaries(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        self.repository.replace_all_baskets(cleaner.clean(rows))
        everything = Filter()

        self.assertEqual(self.queries.count_members(everything), 3898)
        repeats = self.queries.repeat_purchases(everything, 3)
        self.assertEqual(repeats["members_with_repeats"], 1789)
        self.assertEqual(repeats["items"][0],
                         {"item": "whole milk", "members": 459})
        self.assertEqual(len(self.queries.baskets_per_day(everything)),
                         728)
        sizes = self.queries.basket_sizes(everything)
        self.assertEqual(sizes[1], {"size": 2, "baskets": 10012})
        per_member = self.queries.baskets_per_member(everything)
        self.assertEqual(per_member[0], {"baskets": 1, "members": 349})
        self.assertEqual(per_member[2], {"baskets": 3, "members": 811})
        top = self.queries.member_activity(everything, 5)
        self.assertEqual(top[0], {"member_number": 3737, "baskets": 11,
                                  "items_bought": 33})


class TestBasketsWithAny(RepositoryTestCase):
    """How many baskets hold at least one of some items (build log
    entry 251). Bread is in 5 baskets, soda in 3 (all with bread), eggs
    in 3 (one with bread)."""

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.queries = StatisticsQueries(self.manager)

    def test_a_basket_holding_two_of_them_is_counted_once(self):
        self.assertEqual(
            self.queries.baskets_with_any(Filter(), ["bread", "soda"]), 5)

    def test_baskets_of_either_item_are_added(self):
        self.assertEqual(
            self.queries.baskets_with_any(Filter(), ["bread", "eggs"]), 7)

    def test_the_filter_is_applied(self):
        self.assertEqual(
            self.queries.baskets_with_any(Filter(year=2014), ["eggs"]), 1)

    def test_no_names_and_unknown_names_give_none(self):
        self.assertEqual(self.queries.baskets_with_any(Filter(), []), 0)
        self.assertEqual(
            self.queries.baskets_with_any(Filter(), ["o'brien's tea"]), 0)


class TestBuyersPerItem(RepositoryTestCase):
    """How many members bought each item (build log entry 256). Bread:
    members 1000, 2000 and 4000; whole milk: 1000; eggs: 1000, 3000 and
    4000; soda: 1000 and 2000; butter: 4000 and 5000."""

    def setUp(self):
        super().setUp()
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.queries = StatisticsQueries(self.manager)

    def test_each_member_counts_once_per_item(self):
        self.assertEqual(self.queries.buyers_per_item(Filter()), {
            "bread": 3, "butter": 2, "eggs": 3, "soda": 2, "whole milk": 1})

    def test_the_filter_is_applied(self):
        self.assertEqual(self.queries.buyers_per_item(Filter(year=2014)),
                         {"eggs": 1})

"""Tests for the AlgorithmService class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder,
filled with the small set of baskets described in
test_basket_repository (SUMMARY_RECORDS). Across its 8 baskets:
    bread 5 baskets (quantity 5), butter 2 (6), eggs 3 (3), soda 3 (5),
    whole milk 3 (4).
Built with the balanced build, the tree is 3 [eggs, soda, whole milk]
at the top, 2 [butter] to its left and 5 [bread] to its right.
"""

import os
import tempfile
import unittest

from basket_system.algorithm_service import (
    AlgorithmService,
    AlgorithmServiceError,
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


class LinkSettings:
    """Stands in for Settings in the item links tests, with a lower
    minimum and lift so a small set of baskets can show every rule."""

    link_minimum = 2
    strong_lift = 1.2
    related_steps = 2


def names(rows):
    """Return just the item names from table rows, in order."""
    found = []
    for row in rows:
        found.append(row["item"])
    return found


class AlgorithmTestCase(unittest.TestCase):
    """Gives each test a throwaway database with the summary baskets."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        )
        self.repository = BasketRepository(manager)
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.queries = StatisticsQueries(manager)
        self.service = AlgorithmService(self.repository, self.queries,
                                        InputValidator(), LinkSettings())

    def tearDown(self):
        DatabaseManager.forget_instance()
        self.folder.cleanup()

    def statistics(self, fewest=None, most=None, how_many=20, **choices):
        """Return item_statistics for these choices."""
        return self.service.item_statistics(Filter(**choices), fewest,
                                            most, how_many)


class TestRankings(AlgorithmTestCase):

    def test_least_purchased_first_ties_in_name_order(self):
        self.assertEqual(names(self.statistics()["least_purchased"]),
                         ["butter", "eggs", "soda", "whole milk", "bread"])

    def test_most_purchased_first_ties_still_in_name_order(self):
        self.assertEqual(names(self.statistics()["most_purchased"]),
                         ["bread", "eggs", "soda", "whole milk", "butter"])

    def test_a_row_has_baskets_quantity_and_share(self):
        # Bread is in 5 of the 8 baskets: 62.5%.
        self.assertEqual(self.statistics()["most_purchased"][0], {
            "item": "bread", "baskets": 5, "quantity": 5, "share": 62.5,
        })

    def test_quantity_comes_with_the_right_item(self):
        # Butter: 2 baskets, but 6 units.
        least = self.statistics()["least_purchased"][0]
        self.assertEqual([least["item"], least["baskets"],
                          least["quantity"], least["share"]],
                         ["butter", 2, 6, 25.0])

    def test_share_follows_the_filter(self):
        # Member 1000 has 3 baskets, all with whole milk: 100%.
        most = self.statistics(member_number=1000)["most_purchased"][0]
        self.assertEqual([most["item"], most["share"]],
                         ["whole milk", 100.0])

    # A tie at the cut-off: the list is cut at exactly how_many items

    def test_tie_at_the_cut_off_is_cut_in_name_order(self):
        result = self.statistics(how_many=2)
        self.assertEqual(names(result["least_purchased"]),
                         ["butter", "eggs"])
        self.assertEqual(names(result["most_purchased"]),
                         ["bread", "eggs"])

    def test_one_row(self):
        result = self.statistics(how_many=1)
        self.assertEqual(names(result["most_purchased"]), ["bread"])
        self.assertEqual(names(result["least_purchased"]), ["butter"])


class TestFrequencyRange(AlgorithmTestCase):

    def test_no_range_keeps_every_item(self):
        result = self.statistics()
        self.assertEqual([result["items"], result["items_in_range"]],
                         [5, 5])

    def test_range_narrows_both_lists(self):
        result = self.statistics(fewest=3, most=3)
        self.assertEqual(names(result["least_purchased"]),
                         ["eggs", "soda", "whole milk"])
        self.assertEqual(names(result["most_purchased"]),
                         ["eggs", "soda", "whole milk"])
        self.assertEqual([result["items"], result["items_in_range"]],
                         [5, 3])

    # Boundary values: the ends of the range are included

    def test_fewest_equal_to_a_count_keeps_it(self):
        self.assertTrue("butter" in names(
            self.statistics(fewest=2)["least_purchased"]))

    def test_fewest_one_above_a_count_leaves_it_out(self):
        self.assertFalse("butter" in names(
            self.statistics(fewest=3)["least_purchased"]))

    def test_most_equal_to_a_count_keeps_it(self):
        self.assertTrue("bread" in names(
            self.statistics(most=5)["most_purchased"]))

    def test_most_one_below_a_count_leaves_it_out(self):
        self.assertFalse("bread" in names(
            self.statistics(most=4)["most_purchased"]))

    def test_range_with_no_items(self):
        result = self.statistics(fewest=4, most=4)
        self.assertEqual(result["most_purchased"], [])
        self.assertEqual(result["items_in_range"], 0)

    def test_range_does_not_change_the_tree(self):
        self.assertEqual(self.statistics(fewest=3)["levels"],
                         [[3], [2, 5]])


class TestTreeShape(AlgorithmTestCase):

    def test_levels_and_heights(self):
        result = self.statistics()
        # The middle count is at the top, so the tree is balanced.
        self.assertEqual(result["levels"], [[3], [2, 5]])
        # Three different counts: at best 2 levels, at worst 3.
        self.assertEqual(
            [result["height"], result["best_height"],
             result["worst_height"]],
            [2, 2, 3],
        )

    def test_best_height_by_doubling(self):
        # 1 level holds 1 node, 2 hold 3, 3 hold 7, 8 hold 255.
        for nodes, best in [(0, 0), (1, 1), (2, 2), (3, 2), (4, 3),
                            (7, 3), (8, 4), (132, 8)]:
            self.assertEqual(self.service._best_height(nodes), best, nodes)


class TestChecksAndEmptyResults(AlgorithmTestCase):

    # Boundary values for the list length: 0 | 1 and 20 | 21

    def test_list_length_of_zero_is_refused(self):
        with self.assertRaises(AlgorithmServiceError):
            self.statistics(how_many=0)

    def test_list_length_of_twenty_is_allowed(self):
        self.assertEqual(len(self.statistics(how_many=20)["most_purchased"]),
                         5)

    def test_list_length_of_twenty_one_is_refused(self):
        with self.assertRaises(AlgorithmServiceError):
            self.statistics(how_many=21)

    def test_fewest_above_most_is_refused(self):
        with self.assertRaises(AlgorithmServiceError) as caught:
            self.statistics(fewest=4, most=3)
        self.assertTrue("fewest baskets (4)" in str(caught.exception))

    def test_no_matching_baskets(self):
        self.assertEqual(self.statistics(member_number=9999), {
            "most_purchased": [],
            "least_purchased": [],
            "items": 0,
            "items_in_range": 0,
            "levels": [],
            "height": 0,
            "best_height": 0,
            "worst_height": 0,
        })


# For the item links tests: 28 baskets, worked out by hand.
#   Baskets holding each item: apple 9, yogurt 6, dates 6, kiwi 5,
#   melon 5, grapes 7, cheese 4, eggs 3, fig 1.
#   Bought together (lift = share of apple's baskets with the other item
#   / the other item's share of all 28 baskets):
#     apple + yogurt   3   (3/9) / (6/28) = 1.56
#     apple + kiwi     2   (2/9) / (5/28) = 1.24
#     apple + grapes   2   (2/9) / (7/28) = 0.89
#     apple + cheese   1   apple + fig  1   (below the minimum of 2)
#     yogurt + dates   2   1.56          kiwi + dates   2   1.87
#     dates + eggs     2   3.11          cheese + melon 3   4.2
LINK_BASKETS = [
    ["apple", "yogurt"], ["apple", "yogurt"], ["apple", "yogurt"],
    ["yogurt", "dates"], ["yogurt", "dates"],
    ["apple", "kiwi"], ["apple", "kiwi"],
    ["kiwi", "dates"], ["kiwi", "dates"],
    ["dates", "eggs"], ["dates", "eggs"],
    ["apple", "cheese"], ["cheese", "melon"], ["cheese", "melon"],
    ["cheese", "melon"],
    ["apple", "fig"], ["melon"],
    ["apple", "grapes"], ["apple", "grapes"], ["grapes"], ["grapes"],
    ["grapes"], ["grapes"], ["grapes"],
    ["eggs"], ["melon"], ["yogurt"], ["kiwi"],
]


class TestItemLinks(AlgorithmTestCase):

    def setUp(self):
        super().setUp()
        # One basket per member, all on one day.
        records = []
        member = 1000
        for basket in LINK_BASKETS:
            for item in basket:
                records.append({"member_number": member,
                                "date": "2015-03-01", "item": item,
                                "quantity": 1})
            member = member + 1
        self.repository.replace_all_baskets(records)

    def links(self, item="apple", how_many=20):
        """Return item_links for item."""
        return self.service.item_links(item, how_many)

    def test_items_for_the_picker_in_name_order(self):
        self.assertEqual(self.links()["items"], [
            "apple", "cheese", "dates", "eggs", "fig", "grapes", "kiwi",
            "melon", "yogurt",
        ])

    # Also bought: by lift, from at least the minimum of baskets

    def test_also_bought_ranked_by_lift(self):
        self.assertEqual(self.links()["also_bought"], [
            {"item": "yogurt", "together": 3, "confidence": 33.3,
             "lift": 1.56},
            {"item": "kiwi", "together": 2, "confidence": 22.2,
             "lift": 1.24},
            {"item": "grapes", "together": 2, "confidence": 22.2,
             "lift": 0.89},
        ])

    def test_exactly_the_minimum_is_kept_one_below_is_not(self):
        # kiwi: 2 baskets (the minimum) kept; fig: 1 basket left out,
        # even though its lift (3.11) would put it first.
        found = names(self.links()["also_bought"])
        self.assertTrue("kiwi" in found)
        self.assertFalse("fig" in found)

    def test_also_bought_cut_to_how_many(self):
        self.assertEqual(names(self.links(how_many=1)["also_bought"]),
                         ["yogurt"])

    def test_an_item_with_no_partner_above_the_minimum(self):
        result = self.links("fig")
        self.assertEqual(result["also_bought"], [])
        self.assertEqual(result["related"], [])

    # Related items: breadth-first search over strong links

    def test_related_items_by_step_strongest_first(self):
        # yogurt (1.56) comes before kiwi (1.24), though kiwi is first by
        # name; grapes (0.89) is not a strong link. dates is reached in
        # step 2 through yogurt, the strongest first step; eggs would be
        # step 3, past the limit of 2.
        self.assertEqual(self.links()["related"], [
            {"item": "yogurt", "step": 1, "through": "apple",
             "lift": 1.56},
            {"item": "kiwi", "step": 1, "through": "apple", "lift": 1.24},
            {"item": "dates", "step": 2, "through": "yogurt",
             "lift": 1.56},
        ])

    def test_search_stops_after_the_set_number_of_steps(self):
        for row in self.links()["related"]:
            self.assertTrue(row["step"] <= LinkSettings.related_steps)

    def test_search_from_the_middle_of_a_chain(self):
        # From dates: eggs (3.11), kiwi (1.87), yogurt (1.56); then
        # apple through kiwi, the strongest first step linked to it.
        self.assertEqual(self.links("dates")["related"], [
            {"item": "eggs", "step": 1, "through": "dates", "lift": 3.11},
            {"item": "kiwi", "step": 1, "through": "dates", "lift": 1.87},
            {"item": "yogurt", "step": 1, "through": "dates",
             "lift": 1.56},
            {"item": "apple", "step": 2, "through": "kiwi", "lift": 1.24},
        ])

    # Common combinations: by baskets together, ties in name order

    def test_combinations_by_count_ties_in_name_order(self):
        combinations = self.links()["combinations"]
        pairs = []
        for row in combinations:
            pairs.append((row["first"], row["second"], row["together"]))
        self.assertEqual(pairs[:4], [
            ("apple", "yogurt", 3), ("cheese", "melon", 3),
            ("apple", "grapes", 2), ("apple", "kiwi", 2),
        ])
        self.assertEqual(combinations[0]["share"], 10.7)
        self.assertEqual(combinations[0]["lift"], 1.56)

    def test_combinations_cut_to_how_many(self):
        self.assertEqual(len(self.links(how_many=2)["combinations"]), 2)

    # Every pair: the AI-ready associations

    def test_item_associations_every_pair_with_both_confidences(self):
        pairs = self.service.item_associations()
        self.assertEqual(len(pairs), 9)
        # apple + yogurt: 3 baskets of 28 (10.7%); 3 of apple's 9 (33.3%)
        # and 3 of yogurt's 6 (50.0%); lift 1.56; at least the minimum.
        self.assertEqual(pairs[0], {
            "first": "apple", "second": "yogurt", "together": 3,
            "share": 10.7, "confidence first to second": 33.3,
            "confidence second to first": 50.0, "lift": 1.56,
            "trusted": True,
        })

    def test_pairs_below_the_minimum_are_marked_untrusted(self):
        found = {}
        for pair in self.service.item_associations():
            found[pair["first"] + " + " + pair["second"]] = pair["trusted"]
        self.assertFalse(found["apple + fig"])
        self.assertTrue(found["apple + kiwi"])

    # Every item, most purchased first

    def test_all_items_most_first_ties_in_name_order(self):
        names_found = names(self.service.all_items(Filter()))
        # apple 9; grapes 7; dates and yogurt 6; kiwi and melon 5;
        # cheese 4; eggs 3; fig 1.
        self.assertEqual(names_found, [
            "apple", "grapes", "dates", "yogurt", "kiwi", "melon",
            "cheese", "eggs", "fig",
        ])

    # Facts for "How it works"

    # Most connected items: by strong links

    def test_most_connected_by_strong_links(self):
        # Strong links (at least 2 baskets, lift at least 1.2): apple +
        # yogurt, apple + kiwi, yogurt + dates, kiwi + dates, dates +
        # eggs, cheese + melon. dates has 3; apple, kiwi and yogurt 2,
        # in name order; cheese, eggs and melon 1. grapes and fig have
        # none, so they are left out, though apple is linked to them.
        self.assertEqual(self.links()["most_connected"], [
            {"item": "dates", "strong_links": 3, "links": 3, "baskets": 6},
            {"item": "apple", "strong_links": 2, "links": 5, "baskets": 9},
            {"item": "kiwi", "strong_links": 2, "links": 2, "baskets": 5},
            {"item": "yogurt", "strong_links": 2, "links": 2,
             "baskets": 6},
            {"item": "cheese", "strong_links": 1, "links": 2,
             "baskets": 4},
            {"item": "eggs", "strong_links": 1, "links": 1, "baskets": 3},
            {"item": "melon", "strong_links": 1, "links": 1, "baskets": 5},
        ])

    def test_most_connected_does_not_depend_on_the_item(self):
        self.assertEqual(self.links("melon")["most_connected"],
                         self.links("apple")["most_connected"])

    def test_most_connected_keeps_to_the_rows_asked_for(self):
        self.assertEqual(names(self.links(how_many=2)["most_connected"]),
                         ["dates", "apple"])

    def test_most_connected_items_on_its_own(self):
        self.assertEqual(self.service.most_connected_items(20),
                         self.links()["most_connected"])
        with self.assertRaises(AlgorithmServiceError):
            self.service.most_connected_items(0)

    def test_facts(self):
        # Trusted pairs (in at least 2 baskets): apple with yogurt, kiwi
        # and grapes; yogurt + dates; kiwi + dates; dates + eggs; cheese
        # + melon.
        self.assertEqual(self.links()["facts"], {
            "baskets": 28, "items": 9, "pairs": 9, "trusted_pairs": 7,
            "strong_links": 6, "degree": 5,
        })

    # Filtered links (build log entry 209)

    def test_links_within_the_baskets_that_hold_apple(self):
        # The 9 baskets holding apple: yogurt in 3, kiwi and grapes in
        # 2, cheese and fig in 1. apple is in every one of them, so no
        # item is bought with it more often than chance there: every
        # lift is 1.0, and nothing is strong enough to search from.
        result = self.service.item_links("apple", 20, Filter(item="apple"))
        self.assertEqual(result["also_bought"], [
            {"item": "grapes", "together": 2, "confidence": 22.2,
             "lift": 1.0},
            {"item": "kiwi", "together": 2, "confidence": 22.2,
             "lift": 1.0},
            {"item": "yogurt", "together": 3, "confidence": 33.3,
             "lift": 1.0},
        ])
        self.assertEqual(result["related"], [])
        self.assertEqual(result["facts"], {
            "baskets": 9, "items": 6, "pairs": 5, "trusted_pairs": 3,
            "strong_links": 0, "degree": 5,
        })

    def test_one_member_gives_no_trusted_pair(self):
        result = self.service.item_links(
            "apple", 20, Filter(member_number=1000))
        self.assertEqual(result["facts"]["baskets"], 1)
        self.assertEqual(result["facts"]["trusted_pairs"], 0)
        self.assertEqual(result["also_bought"], [])

    def test_an_item_the_filters_leave_out_is_refused(self):
        with self.assertRaises(AlgorithmServiceError) as caught:
            self.service.item_links("melon", 20, Filter(item="apple"))
        self.assertTrue("passes the filters" in str(caught.exception))

    def test_no_filter_and_an_empty_filter_agree(self):
        self.assertEqual(self.service.item_links("apple", 20, Filter()),
                         self.links())

    # Checks

    def test_unknown_item_is_refused(self):
        with self.assertRaises(AlgorithmServiceError) as caught:
            self.links("dragon fruit")
        self.assertTrue("dragon fruit" in str(caught.exception))

    def test_list_length_is_checked(self):
        for bad in [0, 21]:
            with self.assertRaises(AlgorithmServiceError):
                self.links(how_many=bad)
        self.assertEqual(len(self.links(how_many=1)["combinations"]), 1)


class TestLinksOverview(AlgorithmTestCase):
    """What the Item links page shows before an item is chosen (build
    log entry 259): one graph, every item and every trusted pair. It
    must agree with item_links and item_associations. It uses the same
    baskets as TestItemLinks."""

    def setUp(self):
        super().setUp()
        records = []
        member = 1000
        for basket in LINK_BASKETS:
            for item in basket:
                records.append({"member_number": member,
                                "date": "2015-03-01", "item": item,
                                "quantity": 1})
            member = member + 1
        self.repository.replace_all_baskets(records)

    def links(self, item="apple", how_many=20):
        """Return item_links for item."""
        return self.service.item_links(item, how_many)

    def test_every_item_is_listed_most_strong_links_first(self):
        overview = self.service.links_overview(Filter())
        connected = overview["connected"]
        self.assertEqual(len(connected), 9)
        with_links = [row for row in connected if row["strong_links"] > 0]
        expected = self.links(how_many=20)["most_connected"]
        self.assertEqual([row["item"] for row in with_links],
                         [row["item"] for row in expected])
        # Items with no strong link come last, in name order.
        without = [row["item"] for row in connected
                   if row["strong_links"] == 0]
        self.assertEqual(without, sorted(without))
        self.assertEqual(connected[-len(without):],
                         [row for row in connected
                          if row["strong_links"] == 0])

    def test_strongest_links_match_the_first_step_of_the_search(self):
        overview = self.service.links_overview(Filter())
        apple = [row for row in overview["connected"]
                 if row["item"] == "apple"][0]
        first_step = [{"item": row["item"], "lift": row["lift"]}
                      for row in self.links()["related"]
                      if row["step"] == 1]
        self.assertEqual(apple["strongest"], first_step[:3])

    def test_every_trusted_pair_most_baskets_first(self):
        overview = self.service.links_overview(Filter())
        trusted = [pair for pair in self.service.item_associations()
                   if pair["trusted"]]
        self.assertEqual(overview["pairs"], trusted)

    def test_the_facts_match_item_links(self):
        facts = self.service.links_overview(Filter())["facts"]
        expected = dict(self.links()["facts"])
        del expected["degree"]
        self.assertEqual(facts, expected)


class TestRealDataset(AlgorithmTestCase):

    def load_real_dataset(self):
        """Replace the baskets with the real dataset."""
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        self.repository.replace_all_baskets(cleaner.clean(rows))
        return settings

    def test_real_item_links(self):
        settings = self.load_real_dataset()
        service = AlgorithmService(self.repository, self.queries,
                                   InputValidator(), settings)
        result = service.item_links("frankfurter", 5)
        # The hubs are not the best-sellers: whole milk, in the most
        # baskets, has 7 strong links.
        top = []
        for row in result["most_connected"][:3]:
            top.append((row["item"], row["strong_links"]))
        self.assertEqual(top, [("sausage", 9), ("frankfurter", 8),
                               ("canned beer", 7)])
        self.assertEqual(result["also_bought"][0]["item"], "mustard")
        self.assertEqual(result["also_bought"][0]["lift"], 2.3)
        steps = {1: 0, 2: 0}
        for row in result["related"]:
            steps[row["step"]] = steps[row["step"]] + 1
        self.assertEqual(steps, {1: 8, 2: 15})
        top = result["combinations"][0]
        self.assertEqual([top["first"], top["second"], top["together"]],
                         ["other vegetables", "whole milk", 222])

    def test_real_dataset(self):
        self.load_real_dataset()

        result = self.statistics(how_many=3)
        self.assertEqual(result["most_purchased"][0], {
            "item": "whole milk", "baskets": 2363, "quantity": 2502,
            "share": 15.8,
        })
        self.assertEqual(names(result["least_purchased"])[:2],
                         ["kitchen utensil", "preservation products"])
        self.assertEqual(result["items"], 167)
        self.assertEqual(
            [result["height"], result["best_height"],
             result["worst_height"]],
            [8, 8, 132],
        )

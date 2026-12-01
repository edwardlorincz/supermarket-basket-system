"""Tests for the AlgorithmService class.

Run from the Project folder with:  python -m unittest

Each test uses its own throwaway database file in a temporary folder,
filled with the small set of baskets described in
test_basket_repository (SUMMARY_RECORDS). Across its 8 baskets:
    bread 5 baskets (quantity 5), butter 2 (6), eggs 3 (3), soda 3 (5),
    whole milk 3 (4).
Inserted in name order, the tree is 5 [bread] at the top, 2 [butter]
to its left, and 3 [eggs, soda, whole milk] to the right of that.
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
from tests.test_basket_repository import SUMMARY_RECORDS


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
        DatabaseManager._instance = None
        manager = DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        )
        self.repository = BasketRepository(manager)
        self.repository.replace_all_baskets(SUMMARY_RECORDS)
        self.service = AlgorithmService(self.repository, InputValidator())

    def tearDown(self):
        DatabaseManager._instance = None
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
                         [[5], [2], [3]])


class TestTreeShape(AlgorithmTestCase):

    def test_levels_and_heights(self):
        result = self.statistics()
        self.assertEqual(result["levels"], [[5], [2], [3]])
        # Three different counts: at best 2 levels, at worst 3.
        self.assertEqual(
            [result["height"], result["best_height"],
             result["worst_height"]],
            [3, 2, 3],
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


class TestRealDataset(AlgorithmTestCase):

    def test_real_dataset(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        self.repository.replace_all_baskets(cleaner.clean(rows))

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
            [14, 8, 132],
        )

"""Tests for the recommender test script (recommender_test.py).

Run from the Project folder with:  python -m unittest

The script's numbers go into the report, so the functions that work
them out are checked here on baskets small enough to count by hand:

    train  2015-01-01  bread, butter
           2015-01-02  bread, butter
           2015-01-03  bread, jam
           2015-01-04  milk
           2015-01-05  milk, bread
    test   2015-02-01  bread, butter
           2015-02-02  jam
           2015-02-03  milk, jam

In the train baskets: bread is in 4, butter 2, milk 2, jam 1.
Together: bread and butter 2, bread and jam 1, bread and milk 1.
"""

import os
import tempfile
import unittest

from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings
from recommender_test import (
    baskets_from,
    best_first,
    build_graph,
    confidence_scores,
    count_hits,
    count_items,
    draw_chart,
    lift_scores,
    measure,
    popular_scores,
    random_rate,
    split_by_date,
)


def record(member_number, date, item):
    """Return one clean record, shaped as DataCleaner gives it."""
    return {"member_number": member_number, "date": date, "item": item,
            "quantity": 1}


RECORDS = [
    record(1000, "2015-01-01", "bread"),
    record(1000, "2015-01-01", "butter"),
    record(1000, "2015-01-02", "bread"),
    record(1000, "2015-01-02", "butter"),
    record(2000, "2015-01-03", "bread"),
    record(2000, "2015-01-03", "jam"),
    record(2000, "2015-01-04", "milk"),
    record(3000, "2015-01-05", "milk"),
    record(3000, "2015-01-05", "bread"),
    record(1000, "2015-02-01", "bread"),
    record(1000, "2015-02-01", "butter"),
    record(2000, "2015-02-02", "jam"),
    record(3000, "2015-02-03", "milk"),
    record(3000, "2015-02-03", "jam"),
]
SPLIT = "2015-02-01"


class RecommenderTestCase(unittest.TestCase):
    """Gives each test the baskets, split, and the train counts."""

    def setUp(self):
        self.baskets = baskets_from(RECORDS)
        self.train, self.test = split_by_date(self.baskets, SPLIT)
        self.counts = count_items(self.train)
        self.graph = build_graph(self.train)


class TestBasketsAndSplit(RecommenderTestCase):

    def test_a_basket_is_one_member_on_one_date(self):
        self.assertEqual(len(self.baskets), 8)
        self.assertEqual(self.baskets[0],
                         {"date": "2015-01-01", "items": ["bread", "butter"]})

    def test_two_members_on_one_date_are_two_baskets(self):
        baskets = baskets_from([record(1000, "2015-01-01", "bread"),
                                record(2000, "2015-01-01", "jam")])
        self.assertEqual(len(baskets), 2)

    def test_no_records_give_no_baskets(self):
        self.assertEqual(baskets_from([]), [])

    def test_train_is_everything_before_the_split_date(self):
        self.assertEqual(len(self.train), 5)
        for basket in self.train:
            self.assertTrue(basket["date"] < SPLIT)

    def test_test_starts_on_the_split_date(self):
        dates = []
        for basket in self.test:
            dates.append(basket["date"])
        # The basket of jam alone is left out: nothing to suggest from.
        self.assertEqual(dates, ["2015-02-01", "2015-02-03"])

    def test_item_counts_are_how_many_baskets_hold_the_item(self):
        self.assertEqual(self.counts,
                         {"bread": 4, "butter": 2, "jam": 1, "milk": 2})

    def test_the_graph_counts_pairs_in_train_only(self):
        self.assertEqual(self.graph.weight("bread", "butter"), 2)
        self.assertEqual(self.graph.weight("bread", "jam"), 1)
        # Milk and jam are only together in a test basket.
        self.assertEqual(self.graph.weight("milk", "jam"), 0)


class TestBestFirst(unittest.TestCase):

    def test_highest_score_first(self):
        self.assertEqual(best_first({"a": 1, "b": 3, "c": 2}),
                         ["b", "c", "a"])

    def test_equal_scores_are_in_name_order(self):
        self.assertEqual(best_first({"pear": 2, "apple": 2, "fig": 5,
                                     "date": 2}),
                         ["fig", "apple", "date", "pear"])

    def test_no_scores_give_no_items(self):
        self.assertEqual(best_first({}), [])


class TestScores(RecommenderTestCase):

    def test_popular_scores_leave_out_the_basket(self):
        self.assertEqual(popular_scores(["bread"], self.counts),
                         {"butter": 2, "jam": 1, "milk": 2})

    def test_confidence_is_the_share_of_the_basket_items_baskets(self):
        # Bread is in 4 baskets: 2 with butter, 1 with jam, 1 with milk.
        self.assertEqual(
            confidence_scores(["bread"], self.graph, self.counts, 1),
            {"butter": 0.5, "jam": 0.25, "milk": 0.25},
        )

    def test_confidence_is_added_up_over_the_basket(self):
        # Butter is always with bread (2 of 2), milk half the time
        # (1 of 2): 1.0 + 0.5 for bread.
        scores = confidence_scores(["butter", "milk"], self.graph,
                                   self.counts, 1)
        self.assertEqual(scores, {"bread": 1.5})

    def test_weak_links_are_left_out(self):
        self.assertEqual(
            confidence_scores(["bread"], self.graph, self.counts, 2),
            {"butter": 0.5},
        )

    def test_items_in_the_basket_are_never_suggested(self):
        scores = confidence_scores(["bread", "butter"], self.graph,
                                   self.counts, 1)
        self.assertEqual(scores, {"jam": 0.25, "milk": 0.25})
        scores = lift_scores(["bread", "butter"], self.graph, self.counts,
                             5, 1)
        self.assertEqual(sorted(scores), ["jam", "milk"])

    def test_lift_is_together_against_chance(self):
        # 5 train baskets. Bread and butter: together 2, alone 4 and 2,
        # so 2 * 5 / (4 * 2) = 1.25. Bread and jam: 1 * 5 / (4 * 1).
        self.assertEqual(
            lift_scores(["bread"], self.graph, self.counts, 5, 1),
            {"butter": 1.25, "jam": 1.25, "milk": 0.625},
        )

    def test_an_unknown_item_gives_no_scores(self):
        self.assertEqual(
            confidence_scores(["soda"], self.graph, self.counts, 1), {})
        self.assertEqual(
            lift_scores(["soda"], self.graph, self.counts, 5, 1), {})


class TestCountHits(RecommenderTestCase):

    def test_every_item_of_every_test_basket_is_hidden_once(self):
        hits, trials = count_hits(self.test, lambda left: {}, 5)
        self.assertEqual([hits, trials], [0, 4])

    def test_the_rule_is_given_the_items_that_are_left(self):
        seen = []

        def remember(left):
            seen.append(left)
            return {}

        count_hits(self.test, remember, 5)
        self.assertEqual(seen, [["butter"], ["bread"], ["jam"], ["milk"]])

    def test_a_hit_is_the_hidden_item_among_the_suggestions(self):
        # One suggestion from the popular list. Hidden bread (left:
        # butter): bread is suggested, a hit. Hidden butter (left:
        # bread): butter and milk tie on 2 and butter comes first by
        # name, a hit. Hidden milk (left: jam): bread, a miss. Hidden
        # jam (left: milk): bread, a miss.
        hits, trials = count_hits(
            self.test, lambda left: popular_scores(left, self.counts), 1)
        self.assertEqual([hits, trials], [2, 4])

    def test_more_suggestions_cannot_give_fewer_hits(self):
        def popular(left):
            return popular_scores(left, self.counts)

        # With three suggestions every hidden item is found.
        self.assertEqual(count_hits(self.test, popular, 1)[0], 2)
        self.assertEqual(count_hits(self.test, popular, 3)[0], 4)

    def test_no_test_baskets_give_no_trials(self):
        self.assertEqual(count_hits([], lambda left: {}, 5), (0, 0))


class TestRandomRate(RecommenderTestCase):

    def test_the_chance_is_suggestions_over_candidates(self):
        # 4 items in all and 1 left in each basket, so 3 candidates:
        # one suggestion hits 1 time in 3.
        self.assertAlmostEqual(random_rate(self.test, 4, 1), 1 / 3)

    def test_no_test_baskets_give_zero(self):
        self.assertEqual(random_rate([], 4, 1), 0.0)


class TestMeasure(RecommenderTestCase):

    def test_the_whole_test_on_the_small_baskets(self):
        result = measure(self.baskets, SPLIT, 1, 1)
        self.assertEqual(
            [result["train"], result["test"], result["trials"]],
            [5, 2, 4],
        )
        rules = []
        hits = []
        for row in result["rows"]:
            rules.append(row["rule"])
            hits.append(row["hits"])
        self.assertEqual(rules, [
            "Most popular items",
            "Confidence, added up",
            "Lift, added up",
            "Any items (random)",
            "Confidence, test baskets wrongly counted",
        ])
        # Every rule: left butter gives bread (hit); left bread gives
        # butter, first by name where it ties with jam (hit); left jam
        # gives bread, not milk (miss); left milk gives bread, not jam
        # (miss).
        self.assertEqual(hits, [2, 2, 2, None, 2])
        self.assertEqual(result["rows"][0]["rate"], 0.5)
        # 4 items and 1 left in the basket: 1 chance in 3.
        self.assertAlmostEqual(result["rows"][3]["rate"], 1 / 3)

    def test_only_the_train_baskets_are_counted(self):
        # Train: a with b, a with c. Test: b with c, three times. From
        # the train baskets, a is the best-seller and the only item
        # ever bought with b or with c, so every rule suggests a and
        # misses. Counting the test baskets too would make b and c the
        # best-sellers and each other's strongest link: 6 hits of 6.
        baskets = baskets_from([
            record(1000, "2015-01-01", "a"), record(1000, "2015-01-01", "b"),
            record(1000, "2015-01-02", "a"), record(1000, "2015-01-02", "c"),
            record(1000, "2015-02-01", "b"), record(1000, "2015-02-01", "c"),
            record(2000, "2015-02-01", "b"), record(2000, "2015-02-01", "c"),
            record(3000, "2015-02-01", "b"), record(3000, "2015-02-01", "c"),
        ])
        result = measure(baskets, SPLIT, 1, 1)
        self.assertEqual(
            [result["train"], result["test"], result["trials"]],
            [2, 3, 6],
        )
        hits = []
        for row in result["rows"]:
            hits.append(row["hits"])
        self.assertEqual(hits, [0, 0, 0, None, 6])
        # 3 items in the train baskets and 1 left: 1 chance in 2.
        self.assertEqual(result["rows"][3]["rate"], 0.5)
        self.assertEqual(result["rows"][4]["rate"], 1.0)

    def test_counting_the_test_baskets_changes_the_answer(self):
        # Milk and jam are together only in a test basket. With a
        # minimum of 1 and the test baskets wrongly counted, the rule
        # has seen that pair, so it can score what it could not before.
        clean = confidence_scores(["milk"], self.graph, self.counts, 1)
        self.assertTrue("jam" not in clean)
        leaked = confidence_scores(
            ["milk"], build_graph(self.baskets),
            count_items(self.baskets), 1)
        self.assertTrue("jam" in leaked)

    def test_no_baskets_give_rates_of_zero(self):
        result = measure([], SPLIT, 1, 5)
        self.assertEqual(result["trials"], 0)
        for row in result["rows"]:
            self.assertEqual(row["rate"], 0.0)


class TestDrawChart(RecommenderTestCase):

    def test_the_chart_is_saved_in_a_folder_that_was_not_there(self):
        # On a fresh copy of the project there may be no deliverables
        # folder; the script used to stop with an error at this point.
        result = measure(self.baskets, SPLIT, 1, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "Report", "chart.png")
            draw_chart(result, path)
            self.assertTrue(os.path.isfile(path))
            self.assertTrue(os.path.getsize(path) > 0)


class TestRealDataset(unittest.TestCase):

    def test_the_figures_in_the_report(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        cleaner = DataCleaner(InputValidator(), settings.date_format)
        result = measure(baskets_from(cleaner.clean(rows)), "2015-07-01",
                         settings.link_minimum, 5)
        self.assertEqual(
            [result["train"], result["test"], result["trials"]],
            [11484, 3436, 9929],
        )
        hits = []
        for row in result["rows"]:
            hits.append(row["hits"])
        self.assertEqual(hits, [2440, 2311, 623, None, 2558])
        self.assertEqual(round(result["rows"][3]["rate"], 4), 0.0304)

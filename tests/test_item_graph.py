"""Tests for the ItemGraph class.

Run from the Project folder with:  python -m unittest

These tests were written from the agreed specification (build log entry
105) before the graph was written. The graph is an undirected graph on
an adjacency list, as in the graphs tutorial: each item is a node, and
the weight of the edge between two items is how many baskets hold both.
"""

import unittest

from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.input_validator import InputValidator
from basket_system.item_graph import ItemGraph
from basket_system.settings import Settings


def graph_of(*baskets):
    """Return an ItemGraph with each basket (a list of items) added."""
    graph = ItemGraph()
    for basket in baskets:
        graph.add_basket(basket)
    return graph


class TestEmptyGraph(unittest.TestCase):

    def test_no_nodes_and_no_edges(self):
        graph = ItemGraph()
        self.assertEqual(graph.nodes(), [])
        self.assertEqual(graph.edges(), [])

    def test_an_unknown_item_has_nothing(self):
        graph = ItemGraph()
        self.assertEqual(graph.neighbours("soda"), [])
        self.assertEqual(graph.weight("soda", "beef"), 0)
        self.assertEqual(graph.degree("soda"), 0)


class TestNodes(unittest.TestCase):

    def test_add_node(self):
        graph = ItemGraph()
        graph.add_node("soda")
        self.assertEqual(graph.nodes(), ["soda"])
        self.assertEqual(graph.neighbours("soda"), [])

    def test_adding_a_node_twice_keeps_one(self):
        graph = ItemGraph()
        graph.add_node("soda")
        graph.add_node("soda")
        self.assertEqual(graph.nodes(), ["soda"])

    def test_adding_a_node_again_keeps_its_links(self):
        graph = graph_of(["soda", "beef"])
        graph.add_node("soda")
        self.assertEqual(graph.weight("soda", "beef"), 1)

    def test_an_item_bought_alone_is_a_node_with_no_links(self):
        graph = graph_of(["soda"])
        self.assertEqual(graph.nodes(), ["soda"])
        self.assertEqual(graph.edges(), [])
        self.assertEqual(graph.degree("soda"), 0)


class TestEdges(unittest.TestCase):

    def test_add_edge_starts_at_1_in_both_directions(self):
        graph = ItemGraph()
        graph.add_edge("soda", "beef")
        self.assertEqual(graph.weight("soda", "beef"), 1)
        self.assertEqual(graph.weight("beef", "soda"), 1)

    def test_add_edge_creates_both_nodes(self):
        graph = ItemGraph()
        graph.add_edge("soda", "beef")
        self.assertEqual(sorted(graph.nodes()), ["beef", "soda"])

    def test_add_edge_again_adds_1(self):
        # The one change from the tutorial: an edge counts, it is not set.
        graph = ItemGraph()
        graph.add_edge("soda", "beef")
        graph.add_edge("beef", "soda")
        self.assertEqual(graph.weight("soda", "beef"), 2)
        self.assertEqual(graph.weight("beef", "soda"), 2)

    def test_items_never_bought_together_weigh_0(self):
        graph = graph_of(["soda", "beef"], ["eggs", "milk"])
        self.assertEqual(graph.weight("soda", "eggs"), 0)


class TestBaskets(unittest.TestCase):

    def test_a_basket_of_two(self):
        graph = graph_of(["soda", "beef"])
        self.assertEqual(graph.weight("soda", "beef"), 1)
        self.assertEqual(graph.neighbours("soda"), ["beef"])
        self.assertEqual(graph.neighbours("beef"), ["soda"])

    def test_the_same_pair_in_two_baskets_weighs_2(self):
        graph = graph_of(["soda", "beef"], ["beef", "soda", "eggs"])
        self.assertEqual(graph.weight("soda", "beef"), 2)
        self.assertEqual(graph.weight("soda", "eggs"), 1)

    def test_a_basket_of_three_links_every_pair(self):
        graph = graph_of(["soda", "beef", "eggs"])
        self.assertEqual(len(graph.edges()), 3)
        for item in ["soda", "beef", "eggs"]:
            self.assertEqual(graph.degree(item), 2)

    def test_an_empty_basket_adds_nothing(self):
        graph = graph_of([])
        self.assertEqual(graph.nodes(), [])


class TestReadingTheGraph(unittest.TestCase):

    def test_edges_list_each_pair_once_with_its_weight(self):
        graph = graph_of(["soda", "beef"], ["soda", "beef", "eggs"])
        found = []
        for first, second, weight in graph.edges():
            found.append((sorted([first, second]), weight))
        found.sort()
        self.assertEqual(found, [
            (["beef", "eggs"], 1),
            (["beef", "soda"], 2),
            (["eggs", "soda"], 1),
        ])

    def test_degree_counts_different_items_not_baskets(self):
        # soda is with beef twice and with eggs once: 2 different items.
        graph = graph_of(["soda", "beef"], ["soda", "beef"],
                         ["soda", "eggs"])
        self.assertEqual(graph.degree("soda"), 2)

    def test_nodes_lists_every_item_once(self):
        graph = graph_of(["soda", "beef"], ["beef", "eggs"])
        self.assertEqual(sorted(graph.nodes()), ["beef", "eggs", "soda"])


class TestRealDataset(unittest.TestCase):

    def test_real_dataset(self):
        settings = Settings("settings.ini")
        rows = DataLoader(settings.dataset_path).load()
        records = DataCleaner(InputValidator(),
                              settings.date_format).clean(rows)

        # One basket for each member on each date, as the database holds.
        baskets = {}
        for record in records:
            code = str(record["member_number"]) + "_" + record["date"]
            if code not in baskets:
                baskets[code] = []
            baskets[code].append(record["item"])
        graph = ItemGraph()
        for items in baskets.values():
            graph.add_basket(items)

        self.assertEqual(len(graph.nodes()), 167)
        self.assertEqual(len(graph.edges()), 6260)
        self.assertEqual(graph.weight("other vegetables", "whole milk"), 222)
        self.assertEqual(graph.weight("whole milk", "rolls/buns"), 209)

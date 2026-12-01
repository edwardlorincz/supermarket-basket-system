"""Tests for the search tree (TreeNode and SearchTree).

Run from the Project folder with:  python -m unittest

These tests were written from the agreed specification (build log entry
83) before the tree was written, so they check what the tree should do,
not what one version of it happens to do. The tree is a binary search
tree as in the binary trees lab: the key is how many baskets an item is
in, and a node keeps the names of every item with that count.
"""

import unittest

from basket_system.search_tree import SearchTree, TreeNode


def tree_of(pairs):
    """Return a SearchTree with each (count, name) inserted in order."""
    tree = SearchTree()
    for count, name in pairs:
        tree.insert(count, name)
    return tree


def counts_in_order(tree):
    """Return just the counts from the tree's in-order walk."""
    counts = []
    for node in tree.in_order():
        counts.append(node["count"])
    return counts


# The lab's sample tree: 50 at the top, then 30 and 70, then the rest.
LAB_SAMPLE = [(50, "a"), (30, "b"), (70, "c"), (20, "d"), (40, "e"),
              (60, "f"), (80, "g")]


class TestTreeNode(unittest.TestCase):

    def test_a_new_node_holds_its_count_and_one_name(self):
        node = TreeNode(85, "butter")
        self.assertEqual(node.count, 85)
        self.assertEqual(node.names, ["butter"])
        self.assertTrue(node.left is None)
        self.assertTrue(node.right is None)

    # Boundary values: one below | equal to | one above the node's count

    def test_one_below_goes_left(self):
        node = TreeNode(5, "bread")
        node.insert(4, "eggs")
        self.assertEqual(node.left.count, 4)
        self.assertTrue(node.right is None)

    def test_equal_count_joins_the_node(self):
        node = TreeNode(5, "bread")
        node.insert(5, "eggs")
        self.assertEqual(node.names, ["bread", "eggs"])
        self.assertTrue(node.left is None)
        self.assertTrue(node.right is None)

    def test_one_above_goes_right(self):
        node = TreeNode(5, "bread")
        node.insert(6, "eggs")
        self.assertEqual(node.right.count, 6)
        self.assertTrue(node.left is None)

    def test_insert_gives_back_the_same_node(self):
        node = TreeNode(5, "bread")
        self.assertTrue(node.insert(3, "eggs") is node)

    def test_in_order_of_one_node(self):
        self.assertEqual(TreeNode(5, "bread").in_order(),
                         [{"count": 5, "names": ["bread"]}])


class TestEmptyAndSmallTrees(unittest.TestCase):

    def test_empty_tree_has_no_walk_and_no_levels(self):
        tree = SearchTree()
        self.assertEqual(tree.in_order(), [])
        self.assertEqual(tree.levels(), [])

    def test_tree_with_one_item(self):
        tree = tree_of([(5, "eggs")])
        self.assertEqual(tree.in_order(),
                         [{"count": 5, "names": ["eggs"]}])
        self.assertEqual(tree.levels(), [[5]])


class TestInsert(unittest.TestCase):

    def test_smaller_goes_left_and_larger_goes_right(self):
        tree = tree_of([(50, "a"), (30, "b"), (70, "c")])
        self.assertEqual(tree.levels(), [[50], [30, 70]])

    def test_equal_counts_share_a_node(self):
        tree = tree_of([(50, "a"), (30, "bread"), (30, "eggs")])
        self.assertEqual(tree.in_order(), [
            {"count": 30, "names": ["bread", "eggs"]},
            {"count": 50, "names": ["a"]},
        ])
        # The second 30 made no new node, so the tree has two levels.
        self.assertEqual(tree.levels(), [[50], [30]])

    def test_names_keep_the_order_they_were_inserted_in(self):
        # The tree does not sort names: they arrive in name order from
        # the database (build log entry 81).
        tree = tree_of([(5, "soda"), (5, "bread"), (5, "eggs")])
        self.assertEqual(tree.in_order(),
                         [{"count": 5, "names": ["soda", "bread", "eggs"]}])

    def test_no_name_is_lost(self):
        pairs = [(3, "a"), (1, "b"), (3, "c"), (2, "d"), (1, "e")]
        names = []
        for node in tree_of(pairs).in_order():
            for name in node["names"]:
                names.append(name)
        self.assertEqual(sorted(names), ["a", "b", "c", "d", "e"])


class TestInOrderWalk(unittest.TestCase):

    def test_walk_goes_from_least_to_most(self):
        self.assertEqual(counts_in_order(tree_of(LAB_SAMPLE)),
                         [20, 30, 40, 50, 60, 70, 80])

    def test_walk_is_the_same_whatever_the_insert_order(self):
        backwards = []
        for pair in LAB_SAMPLE:
            backwards.insert(0, pair)
        self.assertEqual(counts_in_order(tree_of(backwards)),
                         counts_in_order(tree_of(LAB_SAMPLE)))

    def test_each_count_appears_once(self):
        tree = tree_of([(2, "a"), (1, "b"), (2, "c"), (1, "d")])
        self.assertEqual(counts_in_order(tree), [1, 2])


class TestLevels(unittest.TestCase):

    def test_levels_top_first_left_to_right(self):
        self.assertEqual(tree_of(LAB_SAMPLE).levels(),
                         [[50], [30, 70], [20, 40, 60, 80]])

    def test_levels_show_only_counts(self):
        tree = tree_of([(5, "bread"), (5, "eggs")])
        self.assertEqual(tree.levels(), [[5]])

    def test_lopsided_tree_has_one_level_per_count(self):
        # Inserting counts already sorted makes a straight line: the
        # lab's "skewed trees behave like linked lists".
        tree = tree_of([(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")])
        self.assertEqual(tree.levels(), [[1], [2], [3], [4], [5]])

    def test_height_is_the_number_of_levels(self):
        self.assertEqual(len(tree_of(LAB_SAMPLE).levels()), 3)

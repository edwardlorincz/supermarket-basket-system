"""Tests for the search tree (TreeNode and SearchTree).

Run from the Project folder with:  python -m unittest

These tests were written from the agreed specification (build log entry
83) before the tree was written, so they check what the tree should do,
not what one version of it happens to do. The tree is a binary search
tree as in the binary trees lab: the key is how many baskets an item is
in, and a node keeps the names of every item with that count.

The TestFill and TestTallTrees classes were added with the balanced
build and the loop insert (build log entry 192).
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


def fewest_levels(nodes):
    """Return the fewest levels a tree of that many nodes can have:
    each level holds up to twice as many nodes as the one above."""
    levels = 0
    room = 0
    width = 1
    while room < nodes:
        room = room + width
        width = width * 2
        levels = levels + 1
    return levels


class TestFill(unittest.TestCase):

    def test_an_empty_list_leaves_the_tree_empty(self):
        tree = SearchTree()
        tree.fill([])
        self.assertEqual(tree.in_order(), [])
        self.assertEqual(tree.levels(), [])

    def test_the_middle_count_goes_to_the_top(self):
        tree = SearchTree()
        tree.fill([(10, "a"), (20, "b"), (30, "c"), (40, "d"), (50, "e"),
                   (60, "f"), (70, "g")])
        self.assertEqual(tree.levels(), [[40], [20, 60], [10, 30, 50, 70]])

    def test_the_order_given_does_not_change_the_shape(self):
        sorted_pairs = [(1, "a"), (2, "b"), (3, "c"), (4, "d"), (5, "e")]
        mixed_pairs = [(4, "d"), (1, "a"), (5, "e"), (3, "c"), (2, "b")]
        first = SearchTree()
        first.fill(sorted_pairs)
        second = SearchTree()
        second.fill(mixed_pairs)
        self.assertEqual(first.levels(), [[3], [1, 4], [2, 5]])
        self.assertEqual(second.levels(), first.levels())

    def test_a_filled_tree_has_the_fewest_levels_possible(self):
        for size in [1, 2, 3, 4, 7, 8, 15, 16, 100, 132, 1000]:
            pairs = []
            for count in range(size):
                pairs.append((count, "item " + str(count)))
            tree = SearchTree()
            tree.fill(pairs)
            self.assertEqual(len(tree.levels()), fewest_levels(size), size)

    def test_filling_and_inserting_give_the_same_walk(self):
        pairs = [(50, "a"), (30, "b"), (70, "c"), (30, "d"), (20, "e"),
                 (70, "f"), (10, "g")]
        filled = SearchTree()
        filled.fill(pairs)
        self.assertEqual(filled.in_order(), tree_of(pairs).in_order())

    def test_names_with_one_count_keep_the_order_given(self):
        tree = SearchTree()
        tree.fill([(5, "apples"), (9, "bread"), (5, "cheese"),
                   (5, "dates")])
        self.assertEqual(tree.in_order(), [
            {"count": 5, "names": ["apples", "cheese", "dates"]},
            {"count": 9, "names": ["bread"]},
        ])
        # Two different counts make two nodes, however many names.
        self.assertEqual(tree.levels(), [[5], [9]])

    def test_the_range_search_works_on_a_filled_tree(self):
        pairs = []
        for count in range(1, 101):
            pairs.append((count, "item " + str(count)))
        tree = SearchTree()
        tree.fill(pairs)
        found = []
        for node in tree.in_range(40, 44):
            found.append(node["count"])
        self.assertEqual(found, [40, 41, 42, 43, 44])

    def test_filling_a_tree_that_has_nodes_still_stores_every_pair(self):
        tree = SearchTree()
        tree.fill([(5, "a"), (1, "b")])
        tree.fill([(5, "c"), (3, "d"), (1, "e")])
        self.assertEqual(tree.in_order(), [
            {"count": 1, "names": ["b", "e"]},
            {"count": 3, "names": ["d"]},
            {"count": 5, "names": ["a", "c"]},
        ])

    def test_the_pairs_are_not_changed(self):
        pairs = [(3, "c"), (1, "a"), (2, "b")]
        SearchTree().fill(pairs)
        self.assertEqual(pairs, [(3, "c"), (1, "a"), (2, "b")])


class TestTallTrees(unittest.TestCase):
    """Insert is a loop, so a very tall tree can still be added to."""

    def test_inserting_sorted_counts_past_the_call_limit(self):
        # Python stops at about 1,000 calls inside one another. The
        # lab's insert calls itself once per level, so this straight
        # line of 5,000 counts would stop it; the loop does not. (The
        # walks still call themselves, so only levels() is used here.)
        tree = SearchTree()
        for count in range(5000):
            tree.insert(count, "item " + str(count))
        self.assertEqual(len(tree.levels()), 5000)

    def test_the_same_counts_filled_make_a_short_tree(self):
        pairs = []
        for count in range(5000):
            pairs.append((count, "item " + str(count)))
        tree = SearchTree()
        tree.fill(pairs)
        self.assertEqual(len(tree.levels()), 13)
        self.assertEqual(len(tree.in_order()), 5000)


class TestAgainstAPlainList(unittest.TestCase):
    """The tree's walks give what filtering a sorted list gives, for
    every range over a tree of 200 counts (build log entry 226)."""

    def setUp(self):
        # 200 different counts in an order that is not sorted.
        self.counts = []
        for number in range(200):
            self.counts.append((number * 37) % 200)
        pairs = []
        for count in self.counts:
            pairs.append((count, "item " + str(count)))
        self.tree = SearchTree()
        self.tree.fill(pairs)

    def test_in_order_is_the_sorted_list(self):
        found = []
        for node in self.tree.in_order():
            found.append(node["count"])
        self.assertEqual(found, sorted(self.counts))

    def test_every_range_matches_a_filter(self):
        for low in range(-5, 205, 15):
            for high in range(-5, 205, 15):
                expected = []
                for count in sorted(self.counts):
                    if low <= count <= high:
                        expected.append(count)
                found = []
                for node in self.tree.in_range(low, high):
                    found.append(node["count"])
                self.assertEqual(found, expected, (low, high))

    def test_two_walks_do_not_share_a_list(self):
        first = self.tree.in_range(10, 20)
        second = self.tree.in_range(10, 20)
        first.append("changed")
        self.assertEqual(len(second), 11)


class Untouchable:
    """Stands in for a branch the range search must skip: opening it
    fails the test."""

    def in_range(self, low, high):
        raise AssertionError("the search opened a branch that cannot match")


def counts_in_range(tree, low, high):
    """Return just the counts the tree's range search gives."""
    counts = []
    for node in tree.in_range(low, high):
        counts.append(node["count"])
    return counts


class TestInRange(unittest.TestCase):
    """The range search: only counts from low to high, least first,
    without opening branches that cannot hold a match (build log
    entries 171 and 172). None leaves that end of the range open."""

    def test_both_ends_keep_only_the_counts_between(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 30, 60),
                         [30, 40, 50, 60])

    # Boundary values: the ends of the range are kept

    def test_a_range_of_one_count(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 40, 40), [40])

    def test_one_inside_each_end(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 31, 59),
                         [40, 50])

    def test_only_a_low_end(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 60, None),
                         [60, 70, 80])

    def test_only_a_high_end(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), None, 30),
                         [20, 30])

    def test_no_ends_gives_the_whole_walk(self):
        tree = tree_of(LAB_SAMPLE)
        self.assertEqual(tree.in_range(None, None), tree.in_order())

    def test_a_range_between_two_counts_is_empty(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 41, 49), [])

    def test_a_range_above_every_count_is_empty(self):
        self.assertEqual(counts_in_range(tree_of(LAB_SAMPLE), 90, 100), [])

    def test_tied_names_come_back_together(self):
        tree = tree_of([(5, "bread"), (3, "milk"), (5, "eggs")])
        self.assertEqual(tree.in_range(5, 5),
                         [{"count": 5, "names": ["bread", "eggs"]}])

    def test_empty_tree_gives_nothing(self):
        self.assertEqual(SearchTree().in_range(1, 10), [])

    def test_one_node(self):
        self.assertEqual(TreeNode(5, "bread").in_range(None, None),
                         [{"count": 5, "names": ["bread"]}])

    # The point of the search: branches that cannot match are not opened

    def test_skips_the_smaller_branch_when_low_is_above_the_node(self):
        node = TreeNode(50, "a")
        node.left = Untouchable()
        node.insert(70, "c")
        self.assertEqual(node.in_range(60, 80),
                         [{"count": 70, "names": ["c"]}])

    def test_skips_the_smaller_branch_when_low_equals_the_node(self):
        node = TreeNode(50, "a")
        node.left = Untouchable()
        self.assertEqual(node.in_range(50, None),
                         [{"count": 50, "names": ["a"]}])

    def test_skips_the_larger_branch_when_high_is_below_the_node(self):
        node = TreeNode(50, "a")
        node.insert(30, "b")
        node.right = Untouchable()
        self.assertEqual(node.in_range(10, 40),
                         [{"count": 30, "names": ["b"]}])

    def test_skips_the_larger_branch_when_high_equals_the_node(self):
        node = TreeNode(50, "a")
        node.right = Untouchable()
        self.assertEqual(node.in_range(None, 50),
                         [{"count": 50, "names": ["a"]}])

"""A binary search tree of items, ordered by how often they are bought.

It follows the binary search tree in the binary trees lab (BSTNode).
The key of each node is a count: how many baskets an item is in. A
smaller count goes to the left and a larger one to the right, so the
in-order walk gives the items from least to most purchased.

One change from the lab: the lab ignores a key it already has, but many
items share a count. So each node keeps a list of the names with its
count, and an equal count adds the name to that list.

Three additions:
- a range search (in_range) that joins the lab's search and inorder, so
  a range of counts is found without visiting every node;
- insert is a loop, not the lab's recursion, so adding to a very tall
  tree cannot run into Python's limit on nested calls;
- a balanced build (fill) that adds the middle count first, then the
  middle of each half, so the tree has as few levels as it can.

The walks (in_order and in_range) still call themselves once per level,
as the lab's do, so a tree taller than about 1,000 levels can be added
to but not walked. A tree built with fill never gets near that: a
million different counts make 20 levels.
"""

from collections import deque


class TreeNode:
    """One node: a count, the names of the items with that count, and
    the nodes to its left (smaller counts) and right (larger counts)."""

    def __init__(self, count, name):
        """Make a node for count, holding its first item name."""
        self.count = count
        self.names = [name]
        self.left = None
        self.right = None

    def insert(self, count, name):
        """Put name into the tree below this node, under its count.

        A smaller count goes left and a larger one goes right, as in
        the lab. An equal count adds the name to that node's list.
        The lab's insert calls itself once per level; this one walks
        down in a loop instead, so adding works however tall the tree
        is. Returns this node.
        """
        node = self
        placed = False
        while not placed:
            if count < node.count:
                if node.left is None:
                    node.left = TreeNode(count, name)
                    placed = True
                else:
                    node = node.left
            elif count > node.count:
                if node.right is None:
                    node.right = TreeNode(count, name)
                    placed = True
                else:
                    node = node.right
            else:
                node.names.append(name)
                placed = True
        return self

    def in_order(self, found=None):
        """Return this node and all below it, smallest count first.

        Each node is given as a dictionary {"count", "names"}. found is
        the list the nodes are added to; the caller leaves it out and
        the walk passes it down. Every node is added to that one list
        once, so n nodes cost O(n). (Joining three lists at every level
        instead would copy each node once for every level above it,
        O(n log n).)
        """
        if found is None:
            found = []
        if self.left:
            self.left.in_order(found)
        found.append({"count": self.count, "names": self.names})
        if self.right:
            self.right.in_order(found)
        return found

    def in_range(self, low, high, found=None):
        """Return the nodes from low to high counts, smallest first.

        It joins the lab's search and inorder: like search, it only
        goes down a side that can hold an answer, and like inorder, it
        gives left, this node, then right. Smaller counts are all to
        the left, so the left side is opened only when low is below
        this count, and the right side only when high is above it.
        None leaves that end of the range open. Both ends are included.

        found is the list the nodes are added to, as in in_order. With
        h levels and k nodes in the range, the walk goes down at most
        two paths and adds each answer once: O(h + k).
        """
        if found is None:
            found = []
        if self.left and (low is None or low < self.count):
            self.left.in_range(low, high, found)
        if (low is None or low <= self.count) and \
                (high is None or self.count <= high):
            found.append({"count": self.count, "names": self.names})
        if self.right and (high is None or self.count < high):
            self.right.in_range(low, high, found)
        return found


class SearchTree:
    """The whole tree. It holds the top node (the root), so an empty
    tree, when no basket passes a filter, works like any other."""

    def __init__(self):
        """Start with an empty tree."""
        self.root = None

    def insert(self, count, name):
        """Add an item name under its count."""
        if self.root is None:
            self.root = TreeNode(count, name)
        else:
            self.root.insert(count, name)

    def fill(self, pairs):
        """Add every (count, name) pair, in the order that keeps the
        tree as shallow as it can be.

        The different counts are sorted, then the middle one is added
        first, then the middle of each half, and so on (see
        _middle_first). Every node then has about as many counts on its
        left as on its right, so n different counts make the fewest
        levels possible. Names with the same count share a node, in the
        order they were given.

        It is meant for an empty tree: added to a tree that already has
        nodes, the pairs are still stored correctly, but the shape is
        not promised. Sorting costs O(n log n), paid once when the tree
        is built.
        """
        names_by_count = {}
        for count, name in pairs:
            if count not in names_by_count:
                names_by_count[count] = []
            names_by_count[count].append(name)
        counts = sorted(names_by_count)
        order = self._middle_first(counts, 0, len(counts) - 1, [])
        for count in order:
            for name in names_by_count[count]:
                self.insert(count, name)

    def _middle_first(self, counts, low, high, order):
        """Add counts[low] to counts[high] to order: the middle one,
        then the left half the same way, then the right half.

        counts must be sorted. Returns order.
        """
        if low > high:
            return order
        middle = (low + high) // 2
        order.append(counts[middle])
        self._middle_first(counts, low, middle - 1, order)
        self._middle_first(counts, middle + 1, high, order)
        return order

    def in_order(self):
        """Return every node, least purchased first.

        Each node is a dictionary {"count", "names"}. Empty if the tree
        is empty.
        """
        if self.root is None:
            return []
        return self.root.in_order()

    def in_range(self, low, high):
        """Return the nodes with counts from low to high, least first.

        Each node is a dictionary {"count", "names"}. None leaves that
        end open, so in_range(None, None) is the same as in_order().
        Empty if the tree is empty.
        """
        if self.root is None:
            return []
        return self.root.in_range(low, high)

    def levels(self):
        """Return the counts level by level, top first.

        This is the lab's level-order walk that gives one list per
        level (level_order_levels). Within a level the counts go from
        left to right. The number of lists is the tree's height. Empty
        if the tree is empty.
        """
        if self.root is None:
            return []
        levels = []
        queue = deque([self.root])
        while queue:
            current = []
            # Everything in the queue now is on the same level.
            for _ in range(len(queue)):
                node = queue.popleft()
                current.append(node.count)
                if node.left:
                    queue.append(node.left)
                if node.right:
                    queue.append(node.right)
            levels.append(current)
        return levels

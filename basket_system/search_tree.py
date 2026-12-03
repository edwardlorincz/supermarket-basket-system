"""A binary search tree of items, ordered by how often they are bought.

It follows the binary search tree in the binary trees lab (BSTNode).
The key of each node is a count: how many baskets an item is in. A
smaller count goes to the left and a larger one to the right, so the
in-order walk gives the items from least to most purchased.

One change from the lab: the lab ignores a key it already has, but many
items share a count. So each node keeps a list of the names with its
count, and an equal count adds the name to that list.

One addition: a range search (in_range) that joins the lab's search and
inorder, so a range of counts is found without visiting every node.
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
        the lab. An equal count adds the name to this node's list.
        Returns this node.
        """
        if count < self.count:
            if self.left is None:
                self.left = TreeNode(count, name)
            else:
                self.left.insert(count, name)
        elif count > self.count:
            if self.right is None:
                self.right = TreeNode(count, name)
            else:
                self.right.insert(count, name)
        else:
            self.names.append(name)
        return self

    def in_order(self):
        """Return this node and all below it, smallest count first.

        Each node is given as a dictionary {"count", "names"}.
        """
        left = self.left.in_order() if self.left else []
        right = self.right.in_order() if self.right else []
        return left + [{"count": self.count, "names": self.names}] + right

    def in_range(self, low, high):
        """Return the nodes from low to high counts, smallest first.

        It joins the lab's search and inorder: like search, it only
        goes down a side that can hold an answer, and like inorder, it
        gives left, this node, then right. Smaller counts are all to
        the left, so the left side is opened only when low is below
        this count, and the right side only when high is above it.
        None leaves that end of the range open. Both ends are included.
        """
        left = []
        if self.left and (low is None or low < self.count):
            left = self.left.in_range(low, high)
        middle = []
        if (low is None or low <= self.count) and \
                (high is None or self.count <= high):
            middle = [{"count": self.count, "names": self.names}]
        right = []
        if self.right and (high is None or self.count < high):
            right = self.right.in_range(low, high)
        return left + middle + right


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

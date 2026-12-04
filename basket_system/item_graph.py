"""A graph of which items are bought together, and how often.

It follows the Graph class in the graphs tutorial: an adjacency list
kept in a dictionary, {item: {other item: weight}}. Each item is a node,
and the weight of the edge between two items is how many baskets hold
both. The graph is undirected, because "bought together" works both
ways, so every edge is stored from each end.

One change from the tutorial: there, adding an edge sets its weight;
here it adds 1, so the graph counts its own weights as baskets are
added (build log entry 104).
"""


class ItemGraph:
    """Items as nodes, joined by how many baskets hold both."""

    def __init__(self):
        """Start with no items."""
        self._adjacency = {}

    def add_node(self, item):
        """Add item with no links, if it is not already in the graph."""
        if item not in self._adjacency:
            self._adjacency[item] = {}

    def add_edge(self, first, second):
        """Add 1 to the link between first and second, both ways.

        The link starts at 1 the first time, and either item is added
        if it is new.
        """
        self.add_node(first)
        self.add_node(second)
        self._adjacency[first][second] = (
            self._adjacency[first].get(second, 0) + 1
        )
        self._adjacency[second][first] = (
            self._adjacency[second].get(first, 0) + 1
        )

    def add_basket(self, items):
        """Add one basket: every item, and a link for every pair.

        items are the basket's different items. A basket of k items
        holds k * (k - 1) / 2 pairs, so this is O(k squared); most
        baskets have 2 items.
        """
        for item in items:
            self.add_node(item)
        for first in range(len(items)):
            for second in range(first + 1, len(items)):
                self.add_edge(items[first], items[second])

    def neighbours(self, item):
        """Return the items bought with item (empty if it is unknown)."""
        return list(self._adjacency.get(item, {}).keys())

    def weight(self, first, second):
        """Return how many baskets hold both items, 0 if none do."""
        return self._adjacency.get(first, {}).get(second, 0)

    def nodes(self):
        """Return every item in the graph."""
        return list(self._adjacency.keys())

    def edges(self):
        """Return every pair once, as (first, second, weight).

        Each link is stored from both ends, so each pair is remembered
        in name order and skipped the second time it is met. The pair
        handed back is in the order it was first met, which need not be
        name order.
        """
        seen = set()
        result = []
        for first, links in self._adjacency.items():
            for second, weight in links.items():
                pair = tuple(sorted((first, second)))
                if pair in seen:
                    continue
                seen.add(pair)
                result.append((first, second, weight))
        return result

    def degree(self, item):
        """Return how many different items item is bought with."""
        return len(self._adjacency.get(item, {}))

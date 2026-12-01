"""Answering questions with the system's data structures.

The AlgorithmService class stores no data. Each time it is asked, it
builds the search tree from the database and walks it. It writes no
SQL: it asks the BasketRepository, the only class that does.
"""

from basket_system.search_tree import SearchTree


class AlgorithmServiceError(Exception):
    """Raised when a question is asked in a way that cannot work."""


class AlgorithmService:
    """Uses the search tree to rank items by how often they are bought."""

    def __init__(self, basket_repository, input_validator):
        """Remember the repository to ask and the validator to check
        the user's choices with."""
        self._repository = basket_repository
        self._validator = input_validator

    def item_statistics(self, basket_filter, fewest_baskets, most_baskets,
                        how_many):
        """Return everything the Items tab shows, as a dictionary.

        Only items in the baskets that pass basket_filter count, and
        only items in fewest_baskets to most_baskets baskets are listed
        (None leaves that end of the range open).
        "most_purchased" and "least_purchased": up to how_many items
        each, as {"item", "baskets", "quantity", "share"}, where share
        is the percentage of the chosen baskets the item is in. Items
        with the same count are in name order, and a list is cut at
        exactly how_many items.
        "items": how many items the chosen baskets hold, and
        "items_in_range": how many of them are in the range.
        "levels": the tree's counts level by level, top first;
        "height": how many levels it has; "best_height" and
        "worst_height": the fewest and most levels a tree of that many
        nodes could have.
        Raises AlgorithmServiceError if how_many is not from 1 to 20 or
        the range is not valid.
        """
        for reason in [
            self._validator.check_list_length(how_many),
            self._validator.check_frequency_range(fewest_baskets,
                                                  most_baskets),
        ]:
            if reason is not None:
                raise AlgorithmServiceError(reason)

        counts = self._repository.item_counts(basket_filter)
        quantities = {}
        for row in counts:
            quantities[row["item"]] = row["quantity"]
        chosen_baskets = 0
        for row in self._repository.basket_sizes(basket_filter):
            chosen_baskets = chosen_baskets + row["baskets"]

        tree = self._build_tree(counts)
        nodes = tree.in_order()
        in_range = self._in_range(nodes, fewest_baskets, most_baskets)
        items_in_range = 0
        for node in in_range:
            items_in_range = items_in_range + len(node["names"])

        least = self._rows(in_range, how_many, quantities, chosen_baskets)
        # The walk goes from least to most, so read backwards for the
        # most purchased. Names inside a node stay in name order.
        in_range.reverse()
        most = self._rows(in_range, how_many, quantities, chosen_baskets)

        levels = tree.levels()
        return {
            "most_purchased": most,
            "least_purchased": least,
            "items": len(counts),
            "items_in_range": items_in_range,
            "levels": levels,
            "height": len(levels),
            "best_height": self._best_height(len(nodes)),
            "worst_height": len(nodes),
        }

    def _build_tree(self, counts):
        """Return a search tree of counts, inserted in the order given.

        counts come in name order, which keeps the tree fairly balanced
        and puts tied names in alphabetical order.
        """
        tree = SearchTree()
        for row in counts:
            tree.insert(row["baskets"], row["item"])
        return tree

    def _in_range(self, nodes, fewest_baskets, most_baskets):
        """Return the nodes whose count is in the range, in order."""
        kept = []
        for node in nodes:
            if fewest_baskets is not None and node["count"] < fewest_baskets:
                continue
            if most_baskets is not None and node["count"] > most_baskets:
                continue
            kept.append(node)
        return kept

    def _rows(self, nodes, how_many, quantities, chosen_baskets):
        """Return up to how_many table rows from nodes, in their order."""
        rows = []
        for node in nodes:
            for name in node["names"]:
                if len(rows) == how_many:
                    return rows
                rows.append({
                    "item": name,
                    "baskets": node["count"],
                    "quantity": quantities[name],
                    "share": round(node["count"] * 100 / chosen_baskets, 1),
                })
        return rows

    def _best_height(self, node_count):
        """Return the fewest levels that can hold node_count nodes.

        Each extra level doubles the room: 1 level holds 1 node, 2 hold
        3, 3 hold 7, 4 hold 15, and so on.
        """
        height = 0
        room = 0
        while room < node_count:
            height = height + 1
            room = room * 2 + 1
        return height

"""Answering questions with the system's data structures.

The AlgorithmService class stores no data. Each time it is asked, it
builds the search tree or the item graph from the database and walks
it. It writes no SQL: it asks the BasketRepository for baskets and
StatisticsQueries for counts.

Three measures from market basket analysis are used, each a plain
division: support (the share of all baskets holding an item or pair),
confidence (the share of one item's baskets that also hold another) and
lift (confidence divided by the other item's support: above 1 means the
two are bought together more often than chance).
"""

from collections import deque

from basket_system.filter import Filter
from basket_system.item_graph import ItemGraph
from basket_system.search_tree import SearchTree


class AlgorithmServiceError(Exception):
    """Raised when a question is asked in a way that cannot work."""


class AlgorithmService:
    """Uses the search tree to rank items by how often they are bought,
    and the item graph to find which items go together."""

    def __init__(self, basket_repository, statistics_queries,
                 input_validator, settings):
        """Remember the repository to ask for baskets, the
        StatisticsQueries to ask for counts, the validator to check the
        user's choices with, and the settings that say which links are
        trusted (link_minimum, strong_lift, related_steps)."""
        self._repository = basket_repository
        self._statistics_queries = statistics_queries
        self._validator = input_validator
        self._settings = settings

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
        Raises AlgorithmServiceError if the range is not valid, or if
        how_many is not from 1 to 20 (or to the number of items, when
        there are more).
        """
        reason = self._validator.check_frequency_range(fewest_baskets,
                                                       most_baskets)
        if reason is not None:
            raise AlgorithmServiceError(reason)

        counts = self._statistics_queries.item_counts(basket_filter)
        reason = self._validator.check_list_length(how_many, len(counts))
        if reason is not None:
            raise AlgorithmServiceError(reason)
        quantities = {}
        for row in counts:
            quantities[row["item"]] = row["quantity"]
        chosen_baskets = 0
        for row in self._statistics_queries.basket_sizes(basket_filter):
            chosen_baskets = chosen_baskets + row["baskets"]

        tree = self._build_tree(counts)
        in_range = tree.in_range(fewest_baskets, most_baskets)
        items_in_range = 0
        for node in in_range:
            items_in_range = items_in_range + len(node["names"])

        least = self._rows(in_range, how_many, quantities, chosen_baskets)
        # The walk goes from least to most, so read backwards for the
        # most purchased. Names inside a node stay in name order.
        in_range.reverse()
        most = self._rows(in_range, how_many, quantities, chosen_baskets)

        levels = tree.levels()
        node_count = 0
        for level in levels:
            node_count = node_count + len(level)
        return {
            "most_purchased": most,
            "least_purchased": least,
            "items": len(counts),
            "items_in_range": items_in_range,
            "levels": levels,
            "height": len(levels),
            "best_height": self._best_height(node_count),
            "worst_height": node_count,
        }

    def item_links(self, item, how_many, basket_filter=None):
        """Return everything the Item links page shows, as a dictionary.

        One graph is built from the baskets that pass basket_filter
        (left out, every basket). Lift is measured against those
        baskets alone, so it still says how far a pair beats chance
        within them.
        "items": every item, in name order.
        "also_bought": up to how_many items bought with item in at
        least link_minimum baskets, highest lift first, each
        {"item", "together", "confidence", "lift"}.
        "related": the breadth-first search from item over strong links
        (lift at least strong_lift, from at least link_minimum
        baskets), up to related_steps steps, each {"item", "step",
        "through", "lift"}: the item it was reached from and that
        link's lift.
        "combinations": up to how_many pairs in the most baskets, each
        {"first", "second", "together", "share", "lift"}.
        "facts": the number of "baskets", "items", "pairs",
        "trusted_pairs" (in at least link_minimum baskets) and
        "strong_links", and item's "degree" (how many different items
        it is bought with).
        "most_connected": up to how_many items with the most strong
        links; see most_connected_items.
        Raises AlgorithmServiceError if how_many is not from 1 to 20 or
        item is not in any of the baskets.
        """
        reason = self._validator.check_list_length(how_many)
        if reason is not None:
            raise AlgorithmServiceError(reason)

        if basket_filter is None:
            basket_filter = Filter()
        baskets = self._repository.find_baskets(basket_filter)
        counts = {}
        for row in self._statistics_queries.item_counts(basket_filter):
            counts[row["item"]] = row["baskets"]
        if item not in counts:
            where = "any basket"
            if not basket_filter.is_empty():
                where = "any basket that passes the filters"
            raise AlgorithmServiceError(
                '"' + str(item) + '" is not an item in ' + where
            )

        graph = self._build_graph(baskets)
        total = len(baskets)

        also_bought = {}
        for other in graph.neighbours(item):
            together = graph.weight(item, other)
            if together >= self._settings.link_minimum:
                also_bought[other] = {
                    "item": other,
                    "together": together,
                    "confidence": round(together * 100 / counts[item], 1),
                    "lift": self._lift(graph, counts, total, item, other),
                }

        combinations = self._pairs(graph, counts, total)
        strong_links = 0
        trusted_pairs = 0
        for name in combinations:
            pair = combinations[name]
            if self._is_strong(pair["together"], pair["lift"]):
                strong_links = strong_links + 1
            if pair["together"] >= self._settings.link_minimum:
                trusted_pairs = trusted_pairs + 1

        return {
            "items": sorted(counts),
            "also_bought": self._ranked(also_bought, "lift", how_many),
            "related": self._related(graph, counts, total, item),
            "combinations": self._ranked(combinations, "together",
                                         how_many),
            "most_connected": self._most_connected(graph, counts, total,
                                                   how_many),
            "facts": {
                "baskets": total,
                "items": len(graph.nodes()),
                "pairs": len(combinations),
                "trusted_pairs": trusted_pairs,
                "strong_links": strong_links,
                "degree": graph.degree(item),
            },
        }

    def links_overview(self, basket_filter):
        """Return what the Item links page shows before an item is
        chosen (build log entry 259), from one graph of the baskets that
        pass basket_filter, as a dictionary.

        "connected": every item, most strong links first, ties in name
        order (as most_connected_items, but every item, with none left
        out), each {"item", "strong_links", "links", "baskets",
        "strongest"}, where strongest is up to three of its strong
        links, highest lift first, each {"item", "lift"}.
        "pairs": every trusted pair (in at least link_minimum baskets),
        most baskets first, ties in name order, each as in
        item_associations.
        "facts": the number of "baskets", "items", "pairs" (every pair
        bought together), "trusted_pairs" and "strong_links".
        """
        baskets = self._repository.find_baskets(basket_filter)
        counts = {}
        for row in self._statistics_queries.item_counts(basket_filter):
            counts[row["item"]] = row["baskets"]
        graph = self._build_graph(baskets)
        total = len(baskets)

        connected = {}
        for item in counts:
            strong = []
            if item in graph.nodes():
                strong = self._strong_neighbours(graph, counts, total, item)
            links = 0
            if item in graph.nodes():
                links = graph.degree(item)
            connected[item] = {
                "item": item,
                "strong_links": len(strong),
                "links": links,
                "baskets": counts[item],
                "strongest": strong[:3],
            }

        pairs = self._pairs(graph, counts, total)
        trusted = {}
        strong_links = 0
        for name in pairs:
            pair = pairs[name]
            if pair["trusted"]:
                trusted[name] = pair
            if self._is_strong(pair["together"], pair["lift"]):
                strong_links = strong_links + 1
        return {
            "connected": self._ranked(connected, "strong_links",
                                      len(connected)),
            "pairs": self._ranked(trusted, "together", len(trusted)),
            "facts": {
                "baskets": total,
                "items": len(counts),
                "pairs": len(pairs),
                "trusted_pairs": len(trusted),
                "strong_links": strong_links,
            },
        }

    def all_items(self, basket_filter):
        """Return every item in the baskets that pass basket_filter, most
        purchased first, read from the search tree.

        Each is {"item", "baskets", "quantity", "share"}, as in
        item_statistics; items with the same count are in name order.
        """
        counts = self._statistics_queries.item_counts(basket_filter)
        quantities = {}
        for row in counts:
            quantities[row["item"]] = row["quantity"]
        chosen_baskets = 0
        for row in self._statistics_queries.basket_sizes(basket_filter):
            chosen_baskets = chosen_baskets + row["baskets"]

        nodes = self._build_tree(counts).in_order()
        nodes.reverse()
        return self._rows(nodes, len(counts), quantities, chosen_baskets)

    def most_connected_items(self, how_many):
        """Return up to how_many items with the most strong links, from
        every basket.

        A strong link is one the breadth-first search follows (a lift of
        at least strong_lift, from at least link_minimum baskets). Each
        item is {"item", "strong_links", "links" (how many different
        items it is bought with at all), "baskets"}. Most strong links
        first, ties in name order; an item with no strong link is left
        out. Counted over every link instead, the best-sellers would
        simply come first, because they share a basket with almost
        everything (build log entry 205).
        Raises AlgorithmServiceError if how_many is not from 1 to 20.
        """
        reason = self._validator.check_list_length(how_many)
        if reason is not None:
            raise AlgorithmServiceError(reason)
        everything = Filter()
        baskets = self._repository.find_baskets(everything)
        counts = {}
        for row in self._statistics_queries.item_counts(everything):
            counts[row["item"]] = row["baskets"]
        graph = self._build_graph(baskets)
        return self._most_connected(graph, counts, len(baskets), how_many)

    def item_associations(self):
        """Return every pair of items bought together, from every basket.

        This is the "AI-ready" table: the standard input to association
        rule and recommender models. Each pair is {"first", "second",
        "together", "share" (support, the % of all baskets), "confidence
        first to second", "confidence second to first", "lift",
        "trusted"}, where trusted is True when the pair shares at least
        link_minimum baskets. Most baskets together first, ties in name
        order.
        """
        everything = Filter()
        baskets = self._repository.find_baskets(everything)
        counts = {}
        for row in self._statistics_queries.item_counts(everything):
            counts[row["item"]] = row["baskets"]
        graph = self._build_graph(baskets)
        pairs = self._pairs(graph, counts, len(baskets))
        return self._ranked(pairs, "together", len(pairs))

    def _pairs(self, graph, counts, total):
        """Return every pair in graph, by "first + second", each with its
        support, confidence both ways and lift."""
        pairs = {}
        for first, second, together in graph.edges():
            # Each pair in name order, so it reads the same every time.
            if second < first:
                first, second = second, first
            pairs[first + " + " + second] = {
                "first": first,
                "second": second,
                "together": together,
                "share": round(together * 100 / total, 1),
                "confidence first to second": round(
                    together * 100 / counts[first], 1),
                "confidence second to first": round(
                    together * 100 / counts[second], 1),
                "lift": self._lift(graph, counts, total, first, second),
                "trusted": together >= self._settings.link_minimum,
            }
        return pairs

    def _build_graph(self, baskets):
        """Return an item graph with every basket's items added."""
        graph = ItemGraph()
        for basket in baskets:
            items = []
            for line in basket["items"]:
                items.append(line["item"])
            graph.add_basket(items)
        return graph

    def _lift(self, graph, counts, total, first, second):
        """Return the lift of two items, to two decimal places.

        It is the share of first's baskets that also hold second,
        divided by the share of all baskets that hold second. It is the
        same whichever item comes first.
        """
        confidence = graph.weight(first, second) / counts[first]
        support = counts[second] / total
        return round(confidence / support, 2)

    def _is_strong(self, together, lift):
        """Return True if a link is trusted and strong enough to follow."""
        return (together >= self._settings.link_minimum
                and lift >= self._settings.strong_lift)

    def _strong_neighbours(self, graph, counts, total, item):
        """Return item's strong links, highest lift first, each
        {"item", "lift"}."""
        links = {}
        for other in graph.neighbours(item):
            lift = self._lift(graph, counts, total, item, other)
            if self._is_strong(graph.weight(item, other), lift):
                links[other] = {"item": other, "lift": lift}
        return self._ranked(links, "lift", len(links))

    def _most_connected(self, graph, counts, total, how_many):
        """Return up to how_many items with the most strong links in
        graph; see most_connected_items."""
        connected = {}
        for item in graph.nodes():
            strong = len(self._strong_neighbours(graph, counts, total, item))
            if strong > 0:
                connected[item] = {
                    "item": item,
                    "strong_links": strong,
                    "links": graph.degree(item),
                    "baskets": counts[item],
                }
        return self._ranked(connected, "strong_links", how_many)

    def _related(self, graph, counts, total, start):
        """Return the items reached from start over strong links.

        This is the breadth-first search taught in the graphs tutorial:
        a queue of items to visit, and a record of those already seen,
        here with the step each was reached at and the item it was
        reached from. It stops after related_steps steps, as in the
        tutorial's find_destinations_within_hops. The queue takes items
        in the order they were found, and each item's links are followed
        highest lift first; so an item reachable from two first-step
        items is shown as reached from the one found first, which is the
        one with the higher lift to the start.
        """
        steps = {start: 0}
        queue = deque([start])
        found = []
        while queue:
            item = queue.popleft()
            if steps[item] == self._settings.related_steps:
                continue
            for link in self._strong_neighbours(graph, counts, total, item):
                other = link["item"]
                if other not in steps:
                    steps[other] = steps[item] + 1
                    queue.append(other)
                    found.append({
                        "item": other,
                        "step": steps[other],
                        "through": item,
                        "lift": link["lift"],
                    })
        return found

    def _ranked(self, rows, field, how_many):
        """Return up to how_many of rows, highest field first.

        rows is a dictionary of name: row. Rows with the same value are
        put in name order: the rows are grouped by value in a
        dictionary, the values are sorted, then the names within each
        value. So the order never depends on how the rows were found.
        """
        by_value = {}
        for name in rows:
            value = rows[name][field]
            if value not in by_value:
                by_value[value] = []
            by_value[value].append(name)

        ranked = []
        for value in sorted(by_value, reverse=True):
            for name in sorted(by_value[value]):
                if len(ranked) == how_many:
                    return ranked
                ranked.append(rows[name])
        return ranked

    def _build_tree(self, counts):
        """Return a search tree of counts, with as few levels as it can
        have (see SearchTree.fill).

        counts come in name order, so names with the same count stay in
        alphabetical order.
        """
        pairs = []
        for row in counts:
            pairs.append((row["baskets"], row["item"]))
        tree = SearchTree()
        tree.fill(pairs)
        return tree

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

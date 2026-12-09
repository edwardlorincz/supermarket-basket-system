"""Reading the summaries behind the Statistics page.

The StatisticsQueries class holds the queries that count things: items,
members, repeat purchases, baskets per member, baskets per day and
basket sizes. Each one starts from the baskets that pass a Filter (see
_chosen_baskets), so every filter works on every summary. It only
reads; saving and changing baskets is BasketRepository's work.

These queries were part of BasketRepository until that class grew too
long for one job. They moved here unchanged (build log entry 191).
"""

from basket_system.basket_store import BasketStore


class StatisticsQueries(BasketStore):
    """Reads summaries of the chosen baskets from the database.

    It inherits the DatabaseManager, the _read helper and the
    BASKET_LINES join from BasketStore. If the database cannot be read
    it raises BasketRepositoryError, as BasketRepository does.
    """

    def item_counts(self, basket_filter):
        """Return every item in the chosen baskets, in name order.

        Each item is a dictionary {"item", "baskets", "quantity"}:
        how many of the baskets it is in, and the quantities added up.
        Name order is the order the search tree keeps the names of
        items that have the same count.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT items.name, COUNT(*), SUM(basket_items.quantity) "
            "FROM (" + chosen + ") AS chosen "
            "INNER JOIN basket_items "
            "ON basket_items.transaction_id = chosen.id "
            "INNER JOIN items ON items.id = basket_items.item_id "
            "GROUP BY items.name ORDER BY items.name",
            values,
            "The item counts could not be read",
        )
        items = []
        for name, baskets, quantity in rows:
            items.append(
                {"item": name, "baskets": baskets, "quantity": quantity}
            )
        return items

    def member_activity(self, basket_filter, how_many):
        """Return the how_many most active members.

        Each member is a dictionary {"member_number", "baskets",
        "items_bought"}, where items_bought adds up the quantities.
        Members are ordered by baskets, then by items bought (most
        first), then by member number, so ties always come out the same.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT chosen.member_number, COUNT(*) AS baskets, "
            "SUM(chosen.units) AS items_bought "
            "FROM (" + chosen + ") AS chosen "
            "GROUP BY chosen.member_number "
            "ORDER BY baskets DESC, items_bought DESC, "
            "chosen.member_number LIMIT ?",
            values + [how_many],
            "The members could not be read",
        )
        members = []
        for member_number, baskets, items_bought in rows:
            members.append({
                "member_number": member_number,
                "baskets": baskets,
                "items_bought": items_bought,
            })
        return members

    def count_members(self, basket_filter):
        """Return how many members have a basket that passes the filter.

        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT chosen.member_number FROM (" + chosen + ") AS chosen "
            "GROUP BY chosen.member_number",
            values,
            "The members could not be counted",
        )
        return len(rows)

    def repeat_purchases(self, basket_filter, how_many):
        """Return what members bought again, in two parts.

        A repeat purchase is one member buying the same item in two or
        more baskets. Returns a dictionary:
        "members_with_repeats": how many members have at least one, and
        "items": the how_many items bought again by the most members,
        each {"item", "members"}, most first, ties in name order.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        # One row for each member and item bought in two or more
        # baskets. An item is in a basket at most once, so counting the
        # rows of a group counts that member's baskets with the item.
        repeats = (
            "SELECT chosen.member_number, basket_items.item_id "
            "FROM (" + chosen + ") AS chosen "
            "INNER JOIN basket_items "
            "ON basket_items.transaction_id = chosen.id "
            "GROUP BY chosen.member_number, basket_items.item_id "
            "HAVING COUNT(*) >= 2"
        )
        member_rows = self._read(
            "SELECT repeats.member_number FROM (" + repeats + ") AS repeats "
            "GROUP BY repeats.member_number",
            values,
            "The repeat purchases could not be read",
        )
        item_rows = self._read(
            "SELECT items.name, COUNT(*) AS members "
            "FROM (" + repeats + ") AS repeats "
            "INNER JOIN items ON items.id = repeats.item_id "
            "GROUP BY items.name "
            "ORDER BY members DESC, items.name LIMIT ?",
            values + [how_many],
            "The repeat purchases could not be read",
        )
        items = []
        for name, members in item_rows:
            items.append({"item": name, "members": members})
        return {"members_with_repeats": len(member_rows), "items": items}

    def baskets_per_member(self, basket_filter):
        """Return how many members have each number of baskets.

        Each is a dictionary {"baskets", "members"}, fewest baskets
        first; for example {"baskets": 3, "members": 811} means 811
        members have exactly 3 of the chosen baskets.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT per_member.baskets, COUNT(*) FROM ("
            "SELECT chosen.member_number, COUNT(*) AS baskets "
            "FROM (" + chosen + ") AS chosen "
            "GROUP BY chosen.member_number) AS per_member "
            "GROUP BY per_member.baskets ORDER BY per_member.baskets",
            values,
            "The baskets per member could not be read",
        )
        counts = []
        for baskets, members in rows:
            counts.append({"baskets": baskets, "members": members})
        return counts

    def baskets_per_day(self, basket_filter):
        """Return each date that has a basket, with how many it has.

        Each day is a dictionary {"date", "baskets"}, earliest first.
        Days with no basket are not listed.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT chosen.date, COUNT(*) FROM (" + chosen + ") AS chosen "
            "GROUP BY chosen.date ORDER BY chosen.date",
            values,
            "The baskets per day could not be read",
        )
        days = []
        for date, baskets in rows:
            days.append({"date": date, "baskets": baskets})
        return days

    def basket_sizes(self, basket_filter):
        """Return each basket size found, with how many baskets have it.

        A basket's size is how many different items it holds. Each size
        is a dictionary {"size", "baskets"}, smallest first.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT chosen.size, COUNT(*) FROM (" + chosen + ") AS chosen "
            "GROUP BY chosen.size ORDER BY chosen.size",
            values,
            "The basket sizes could not be read",
        )
        sizes = []
        for size, baskets in rows:
            sizes.append({"size": size, "baskets": baskets})
        return sizes

    def buyers_per_item(self, basket_filter):
        """Return how many different members bought each item in the
        chosen baskets, as a dictionary of item name: members.

        Used for an item's return rate: of the members who bought it,
        how many bought it again. One row per member and item is made
        first (grouped), then those rows are counted per item.
        Raises BasketRepositoryError if the database cannot be read.
        """
        chosen, values = self._chosen_baskets(basket_filter)
        rows = self._read(
            "SELECT items.name, COUNT(*) FROM ("
            "SELECT chosen.member_number, basket_items.item_id "
            "FROM (" + chosen + ") AS chosen "
            "INNER JOIN basket_items "
            "ON basket_items.transaction_id = chosen.id "
            "GROUP BY chosen.member_number, basket_items.item_id"
            ") AS bought "
            "INNER JOIN items ON items.id = bought.item_id "
            "GROUP BY items.name",
            values,
            "The buyers of each item could not be read",
        )
        buyers = {}
        for name, members in rows:
            buyers[name] = members
        return buyers

    def baskets_with_any(self, basket_filter, item_names):
        """Return how many of the chosen baskets hold at least one of
        item_names (a list of item names).

        Used by the Overview to say how many baskets the most purchased
        items reach together. A basket holding two of them is counted
        once: the rows are grouped by basket. 0 when item_names is
        empty. Raises BasketRepositoryError if the database cannot be
        read.
        """
        if len(item_names) == 0:
            return 0
        chosen, values = self._chosen_baskets(basket_filter)
        # One "items.name = ?" for each name, joined by OR, with the
        # names passed separately so none can run as SQL.
        names = " OR ".join(["items.name = ?"] * len(item_names))
        rows = self._read(
            "SELECT basket_items.transaction_id "
            "FROM (" + chosen + ") AS chosen "
            "INNER JOIN basket_items "
            "ON basket_items.transaction_id = chosen.id "
            "INNER JOIN items ON items.id = basket_items.item_id "
            "WHERE " + names + " "
            "GROUP BY basket_items.transaction_id",
            values + list(item_names),
            "The baskets could not be counted",
        )
        return len(rows)

    # The baskets every summary starts from

    def _chosen_baskets(self, basket_filter):
        """Return the SQL for the baskets that pass basket_filter.

        It gives one row for each basket: its id, member_number, date,
        size (how many different items) and units (the quantities
        added up). Other queries read it as a table named "chosen".
        Returns the SQL text and the list of values for its "?"s.
        """
        join, join_values = basket_filter.item_join()
        where, where_values = basket_filter.where_clause()
        having, having_values = basket_filter.having_clause()
        chosen = (
            "SELECT transactions.id, transactions.member_number, "
            "transactions.date, COUNT(*) AS size, "
            "SUM(basket_items.quantity) AS units "
            + self.BASKET_LINES + " " + join + " " + where
            + " GROUP BY transactions.id " + having
        )
        return chosen, join_values + where_values + having_values

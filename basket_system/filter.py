"""Narrowing down which baskets are shown.

The Filter class holds every filter choice the user has made. It is the
only place that turns those choices into SQL, and it always passes the
values separately with "?" placeholders, so text typed by a user can
never run as SQL.

A filter that is left as None is not applied. A basket is kept only if
it passes every filter that is set.
"""


class Filter:
    """Holds the filter choices and turns them into SQL."""

    MONTHS = [
        "January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December",
    ]

    def __init__(self, member_number=None, item=None, date_from=None,
                 date_to=None, month=None, year=None, smallest_basket=None,
                 largest_basket=None):
        """Remember the choices. Each one is None when it is not set.

        member_number, year, smallest_basket and largest_basket are
        whole numbers. item is a tidied item name. date_from and date_to
        are text written YYYY-MM-DD. month is a whole number from 1
        (January) to 12 (December). Basket size is the number of
        different items in a basket.
        """
        self._member_number = member_number
        self._item = item
        self._date_from = date_from
        self._date_to = date_to
        self._month = month
        self._year = year
        self._smallest_basket = smallest_basket
        self._largest_basket = largest_basket

    def is_empty(self):
        """Return True if no filter is set, so every basket is shown."""
        choices = [
            self._member_number, self._item, self._date_from,
            self._date_to, self._month, self._year,
            self._smallest_basket, self._largest_basket,
        ]
        for choice in choices:
            if choice is not None:
                return False
        return True

    def item_join(self):
        """Return the SQL that keeps only baskets holding the item.

        It is a sub query in the FROM part, joined like a table and
        named with AS (SQL Intermediate lab): the item's basket ids,
        found through the items name and the basket_items item_id
        indexes. Joining it to transactions keeps every line of those
        baskets, not only the item's own line. Testing the item after
        GROUP BY instead (a HAVING condition) would make SQLite read
        every basket line, since it cannot know which baskets hold the
        item before reading them.

        Goes straight after the tables in a query. Returns the text
        (empty if no item is set) and the list of values for its "?".
        """
        if self._item is None:
            return "", []
        text = (
            "INNER JOIN (SELECT basket_items.transaction_id "
            "FROM basket_items INNER JOIN items "
            "ON items.id = basket_items.item_id WHERE items.name = ?) "
            "AS with_item ON with_item.transaction_id = transactions.id"
        )
        return text, [self._item]

    def where_clause(self):
        """Return the SQL that picks baskets by member and date.

        Returns two things: the text to put after the tables in a query
        (it starts with WHERE, or is empty if nothing is set) and the
        list of values for its "?" placeholders.
        """
        conditions = []
        values = []

        if self._member_number is not None:
            conditions.append("transactions.member_number = ?")
            values.append(self._member_number)
        if self._date_from is not None:
            conditions.append("transactions.date >= ?")
            values.append(self._date_from)
        if self._date_to is not None:
            conditions.append("transactions.date <= ?")
            values.append(self._date_to)
        if self._year is not None:
            # Dates are stored year first, such as 2015-07-21.
            conditions.append("transactions.date LIKE ?")
            values.append(str(self._year) + "-%")
        if self._month is not None:
            conditions.append("transactions.date LIKE ?")
            values.append("%-" + self._two_digits(self._month) + "-%")

        return self._join("WHERE", conditions), values

    def having_clause(self):
        """Return the SQL that picks baskets by their size.

        It is used after GROUP BY, when each group is one basket.
        Returns the text (it starts with HAVING, or is empty) and the
        list of values for its "?" placeholders.
        """
        conditions = []
        values = []

        if self._smallest_basket is not None:
            conditions.append("COUNT(*) >= ?")
            values.append(self._smallest_basket)
        if self._largest_basket is not None:
            conditions.append("COUNT(*) <= ?")
            values.append(self._largest_basket)

        return self._join("HAVING", conditions), values

    def describe(self):
        """Return what is applied in plain English, in one line.

        For example "Member 2552 · Year: 2015". Empty if nothing is set.
        Used where there is no room for chips, such as a file's name.
        """
        labels = []
        for name, label in self.parts():
            labels.append(label)
        return " · ".join(labels)

    def parts(self):
        """Return each applied filter on its own, in a fixed order.

        Each part is (name, label), such as ("year", "Year: 2015"); the
        Filters bar shows one chip per part. The two basket size ends
        make one part, "size". Empty if nothing is set.
        """
        parts = []
        if self._member_number is not None:
            parts.append(("member", "Member " + str(self._member_number)))
        if self._item is not None:
            parts.append(("item", "Item: " + self._item))
        if self._date_from is not None:
            parts.append(("from", "From " + self._date_from))
        if self._date_to is not None:
            parts.append(("to", "To " + self._date_to))
        if self._month is not None:
            parts.append(("month", "Month: " + self.MONTHS[self._month - 1]))
        if self._year is not None:
            parts.append(("year", "Year: " + str(self._year)))

        smallest = self._smallest_basket
        largest = self._largest_basket
        if smallest is not None and smallest == largest:
            # One size (from "Filter by 2-item baskets"): "Basket size: 2",
            # not "2 to 2".
            parts.append(("size", "Basket size: " + str(smallest)))
        elif smallest is not None and largest is not None:
            parts.append(("size", "Basket size: " + str(smallest) + " to "
                          + str(largest)))
        elif smallest is not None:
            parts.append(("size", "Basket size: " + str(smallest)
                          + " or more"))
        elif largest is not None:
            parts.append(("size", "Basket size: " + str(largest)
                          + " or fewer"))
        return parts

    def without(self, name):
        """Return a new Filter with the part called name taken away and
        every other part kept. This filter is not changed.

        Raises ValueError if name is not one of the parts' names.
        """
        choices = {
            "member": self._member_number, "item": self._item,
            "from": self._date_from, "to": self._date_to,
            "month": self._month, "year": self._year,
            "smallest": self._smallest_basket,
            "largest": self._largest_basket,
        }
        if name == "size":
            choices["smallest"] = None
            choices["largest"] = None
        elif name in ["member", "item", "from", "to", "month", "year"]:
            choices[name] = None
        else:
            raise ValueError("There is no filter part called " + name)
        return Filter(
            member_number=choices["member"], item=choices["item"],
            date_from=choices["from"], date_to=choices["to"],
            month=choices["month"], year=choices["year"],
            smallest_basket=choices["smallest"],
            largest_basket=choices["largest"],
        )

    def _join(self, keyword, conditions):
        """Return keyword followed by the conditions joined with AND."""
        if len(conditions) == 0:
            return ""
        return keyword + " " + " AND ".join(conditions)

    def _two_digits(self, number):
        """Return a whole number as two digits, such as 07 for 7."""
        if number < 10:
            return "0" + str(number)
        return str(number)

    @property
    def member_number(self):
        """The member whose baskets are kept, or None."""
        return self._member_number

    @property
    def item(self):
        """The item a basket must contain, or None."""
        return self._item

    @property
    def date_from(self):
        """The earliest date kept, written YYYY-MM-DD, or None."""
        return self._date_from

    @property
    def date_to(self):
        """The latest date kept, written YYYY-MM-DD, or None."""
        return self._date_to

    @property
    def month(self):
        """The month kept, 1 to 12, in any year, or None."""
        return self._month

    @property
    def year(self):
        """The year kept, or None."""
        return self._year

    @property
    def smallest_basket(self):
        """The fewest different items a basket may have, or None."""
        return self._smallest_basket

    @property
    def largest_basket(self):
        """The most different items a basket may have, or None."""
        return self._largest_basket

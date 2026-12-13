"""Writing a SELECT query from a few choices.

The QueryBuilder class is the SQL page's "Build a query" panel:
the user picks what to count, what to
count it for, which baskets to include, the order and how many rows,
and the builder writes the query into the query box, where it can be
read, changed and run like any other. It also says in plain words what
the query will count.

It only writes text; it never runs a query. The query uses only SQL
from the labs: INNER JOIN (SQL Joins), WHERE with = and BETWEEN, COUNT,
SUM and DISTINCT, GROUP BY, ORDER BY and LIMIT (SQL Basics and
Intermediate). The query box's query is checked by
InputValidator.check_select_query and run read only, as a typed one is.
"""


class QueryBuilderError(Exception):
    """Raised when the choices cannot make a query."""


class QueryBuilder:
    """Builds a SELECT query, and its summary, from the user's choices."""

    # What can be counted: the SQL that counts it and the column's name.
    COUNTS = {
        "Baskets": ("COUNT(DISTINCT transactions.id)", "baskets"),
        "Items bought": ("SUM(basket_items.quantity)", "items_bought"),
        "Members": ("COUNT(DISTINCT transactions.member_number)",
                    "members"),
    }

    # What it can be counted for: the column grouped by, or None for one
    # total.
    GROUPS = {
        "Item": "items.name",
        "Member": "transactions.member_number",
        "Day": "transactions.date",
        "Total only": None,
    }

    # Which baskets can be included.
    ONLY = ["Everything", "One item", "One member", "One year"]

    # The orders a grouped count can be listed in.
    SORTS = ["Highest first", "Lowest first", "In order"]

    # The most rows a built query asks for: the most the SQL page shows.
    MOST_ROWS = 10000

    def __init__(self, input_validator):
        """Remember the validator that checks a typed member number."""
        self._validator = input_validator

    def check(self, count, group, only, value, rows):
        """Return why the choices cannot make a query, or None.

        value is the item, member number or year typed for "One item",
        "One member" or "One year" (ignored for "Everything"); rows is
        how many rows to list for a grouped count.
        """
        if count not in self.COUNTS:
            return "Count must be one of " + ", ".join(self.COUNTS)
        if group not in self.GROUPS:
            return "For each must be one of " + ", ".join(self.GROUPS)
        if only not in self.ONLY:
            return "Only include must be one of " + ", ".join(self.ONLY)
        if count == "Members" and group == "Member":
            return "Counting members for each member would give 1 each"
        text = str(value).strip() if value is not None else ""
        if only == "One item" and text == "":
            return "Choose the item to include"
        if only == "One member":
            reason = self._validator.check_member_number(text)
            if reason is not None:
                return reason
        if only == "One year" and (len(text) != 4 or not text.isdigit()):
            return "Year must be four digits, such as 2015"
        if self.GROUPS[group] is not None and (
                rows < 1 or rows > self.MOST_ROWS):
            return ("Rows to show must be from 1 to "
                    + format(self.MOST_ROWS, ",") + ", not " + str(rows))
        return None

    def build(self, count, group, only, value, sort, rows):
        """Return the SELECT query for the choices, one clause a line.

        Raises QueryBuilderError if the choices cannot make one (see
        check).
        """
        reason = self.check(count, group, only, value, rows)
        if reason is not None:
            raise QueryBuilderError(reason)
        counted, name = self.COUNTS[count]
        column = self.GROUPS[group]
        selected = counted + " AS " + name
        if column is not None:
            selected = column + ", " + selected
        lines = [
            "SELECT " + selected,
            "FROM transactions",
            "INNER JOIN basket_items",
            "    ON basket_items.transaction_id = transactions.id",
            "INNER JOIN items ON items.id = basket_items.item_id",
        ]
        where = self._where(only, value)
        if where is not None:
            lines.append(where)
        if column is not None:
            lines.append("GROUP BY " + column)
            if sort == "In order":
                lines.append("ORDER BY " + column)
            else:
                direction = "DESC"
                if sort == "Lowest first":
                    direction = "ASC"
                # Ties in the order of the column, so the list is the
                # same every time.
                lines.append("ORDER BY " + name + " " + direction + ", "
                             + column)
            lines.append("LIMIT " + str(rows))
        return "\n".join(lines)

    def summary(self, count, group, only, value, sort, rows):
        """Return what the query will count, in one plain sentence, such
        as "Counts baskets for each item, highest first, top 10."."""
        counted = count.lower()
        for_each = {
            "Item": "for each item",
            "Member": "for each member",
            "Day": "for each day",
            "Total only": "in total",
        }[group]
        text = "Counts " + counted + " " + for_each
        value = str(value).strip() if value is not None else ""
        if only == "One item":
            # The WHERE line keeps only that item's rows, so the count is
            # of that item alone, not of everything in its baskets.
            text = text + ", only for " + value
        elif only == "One member":
            text = text + ", only for member " + value
        elif only == "One year":
            text = text + ", only in " + value
        if self.GROUPS[group] is not None:
            if sort == "In order":
                text = text + ", " + self.order_name(group).lower()
            else:
                text = (text + ", " + sort.split(" ")[0].lower()
                        + " first, top " + format(rows, ","))
        return text + "."

    def order_name(self, group):
        """Return what "In order" means for group, for the Sort list:
        "A to Z", "By date" or "By member number"."""
        if group == "Day":
            return "By date"
        if group == "Member":
            return "By member number"
        return "A to Z"

    def _where(self, only, value):
        """Return the WHERE line for the baskets included, or None."""
        text = str(value).strip() if value is not None else ""
        if only == "One item":
            # A ' inside a name is written twice, as SQL text needs.
            return "WHERE items.name = '" + text.replace("'", "''") + "'"
        if only == "One member":
            return "WHERE transactions.member_number = " + str(int(text))
        if only == "One year":
            return ("WHERE transactions.date BETWEEN '" + text
                    + "-01-01' AND '" + text + "-12-31'")
        return None

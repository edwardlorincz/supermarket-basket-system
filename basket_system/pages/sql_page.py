"""The SQL queries page: the user's own SELECT queries, read only, with
examples to start from.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLogger
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page


class SqlPage(Page):
    """Runs the user's SELECT queries and shows the result."""

    def __init__(self, activity_logger, report_exporter, input_validator,
                 basket_repository):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._input_validator = input_validator
        self._basket_repository = basket_repository

    TITLE = "SQL queries"

    # Ready-made queries, one for each main scenario question. Picking
    # one puts it in the query box. Each uses only SQL the labs teach.
    EXAMPLE_QUERIES = {
        "Most purchased items": (
            "SELECT items.name, COUNT(*) AS baskets\n"
            "FROM basket_items\n"
            "INNER JOIN items ON items.id = basket_items.item_id\n"
            "GROUP BY items.name\n"
            "ORDER BY baskets DESC\n"
            "LIMIT 10"
        ),
        "Most active members": (
            "SELECT member_number, COUNT(*) AS baskets\n"
            "FROM transactions\n"
            "GROUP BY member_number\n"
            "ORDER BY baskets DESC, member_number\n"
            "LIMIT 10"
        ),
        "Baskets on each day": (
            "SELECT date, COUNT(*) AS baskets\n"
            "FROM transactions\n"
            "GROUP BY date\n"
            "ORDER BY date"
        ),
        "One member's baskets": (
            "SELECT transactions.date, items.name, basket_items.quantity\n"
            "FROM transactions\n"
            "INNER JOIN basket_items\n"
            "    ON basket_items.transaction_id = transactions.id\n"
            "INNER JOIN items ON items.id = basket_items.item_id\n"
            "WHERE transactions.member_number = 1808\n"
            "ORDER BY transactions.date, items.name"
        ),
        "Items bought with whole milk": (
            "SELECT items.name, COUNT(*) AS baskets\n"
            "FROM (SELECT basket_items.transaction_id\n"
            "      FROM basket_items\n"
            "      INNER JOIN items ON items.id = basket_items.item_id\n"
            "      WHERE items.name = 'whole milk') AS milk\n"
            "INNER JOIN basket_items\n"
            "    ON basket_items.transaction_id = milk.transaction_id\n"
            "INNER JOIN items ON items.id = basket_items.item_id\n"
            "GROUP BY items.name\n"
            "-- whole milk itself comes first, in all of its baskets\n"
            "ORDER BY baskets DESC\n"
            "LIMIT 11"
        ),
        "Average basket size": (
            "SELECT AVG(lines) AS average_items\n"
            "FROM (SELECT transaction_id, COUNT(*) AS lines\n"
            "      FROM basket_items\n"
            "      GROUP BY transaction_id) AS sizes"
        ),
    }

    # The tables a query can read, and their columns.
    QUERY_TABLES = [
        ("members", "member_number"),
        ("items", "id, name"),
        ("transactions", "id, basket_code, member_number, date "
                         "(written year first, such as 2015-07-21)"),
        ("basket_items", "transaction_id, item_id, quantity"),
    ]

    def draw(self):
        """Let the user run their own SELECT queries, read only."""
        st.title(self._page_title("SQL queries"))
        st.badge("Read only", icon=":material/lock:")
        st.caption(
            "SELECT queries run here; baskets are changed on the Records "
            "page."
        )
        with st.container(border=True):
            st.selectbox(
                "Example queries", list(self.EXAMPLE_QUERIES), index=None,
                placeholder="Pick one to put it in the box",
                key="sql_example", on_change=self._use_example,
            )
            query = st.text_area("Query", height=200, key="sql_text")
            if st.button("Run query", type="primary"):
                self._run_query(query)

            with st.expander("Tables you can query"):
                for table, columns in self.QUERY_TABLES:
                    st.markdown("- **" + table + "**: " + columns)

        result = st.session_state.get("sql_result")
        # A result is shown only under the query that made it: once the
        # box is changed or emptied, the old result is not shown.
        if result is None or st.session_state.get("sql_query") != query:
            return
        names = self._column_names(result["columns"])
        # One list per column, so a result with no rows still has its
        # column headings, on screen and in the CSV file.
        table = {}
        for name in names:
            table[name] = []
        for row in result["rows"]:
            for number in range(len(names)):
                table[names[number]].append(row[number])
        with st.container(border=True):
            st.dataframe(table, hide_index=True, width="stretch")
            if result["more"]:
                st.caption(
                    "The first " + self._number(len(result["rows"]))
                    + " rows; the query gives more. Add a WHERE or a "
                    "LIMIT to see the rest."
                )
            else:
                st.caption(self._count(len(result["rows"]), "row"))
            self._download_button(table, "sql result", False)

    def _column_names(self, columns):
        """Return columns with every name different.

        A query can give two columns the same name: SELECT * from two
        joined tables gives two called id. The table on the page and
        the CSV file need a different name for each, or the second
        would take the place of the first, so a repeat is numbered:
        id, id (2), id (3). A number is passed over if the query has a
        column of its own with that very name, so only repeats are
        ever renamed.
        """
        names = []
        for column in columns:
            name = column
            number = 1
            while name in names or (number > 1 and name in columns):
                number = number + 1
                name = column + " (" + str(number) + ")"
            names.append(name)
        return names

    def _use_example(self):
        """Put the picked example query in the query box."""
        example = st.session_state["sql_example"]
        if example is not None:
            st.session_state["sql_text"] = self.EXAMPLE_QUERIES[example]

    def _run_query(self, query):
        """Check and run query, keep its result, and log it.

        An item name copied from the page carries the zero-width space
        ScreenPart._plain adds (which is not seen); it is taken out
        before the query is checked and run, so the name matches the
        one stored.
        """
        st.session_state["sql_result"] = None
        # The box's own text is kept, so the result stays shown under it.
        typed = query
        query = query.replace("\u200b", "")
        reason = self._input_validator.check_select_query(query)
        if reason is not None:
            st.error(self._plain(reason))
            return
        try:
            result = self._basket_repository.run_select(query)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        st.session_state["sql_result"] = result
        st.session_state["sql_query"] = typed
        # The query on one line, cut short, and how many rows it gave.
        short = " ".join(query.split())
        if len(short) > 60:
            short = short[:60] + "..."
        rows = self._count(len(result["rows"]), "row")
        if result["more"]:
            rows = "more than " + rows
        self._log(ActivityLogger.SQL_RUN, short + " (" + rows + ")")

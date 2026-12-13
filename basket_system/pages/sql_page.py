"""The SQL queries page: the user's own SELECT queries, read only, with
ready-made queries to start from and a builder that writes one.

One white panel holds the query: its title says where
it came from, "Find a query" opens a pop-up of ready-made queries with a
search and a preview, and "Build a query" turns the side panel into the
query builder (QueryBuilder, a new feature). Otherwise the side panel
lists the four tables and marks the ones the query reads. The result is
a second panel: the rows on the left, as many as Rows to show asks, and
a summary on the right.
"""

import re

import base64

import streamlit as st

from basket_system.activity_logger import ActivityLogger
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page
from basket_system.query_builder import QueryBuilder


class SqlPage(Page):
    """Runs the user's SELECT queries and shows the result."""

    def __init__(self, activity_logger, report_exporter, input_validator,
                 basket_repository):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._input_validator = input_validator
        self._basket_repository = basket_repository
        self._builder = QueryBuilder(input_validator)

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

    # What each ready-made query gives, in a few words.
    EXAMPLE_ABOUT = {
        "Most purchased items": "Top ten items by baskets",
        "Most active members": "Members with the most baskets",
        "Baskets on each day": "One row per day",
        "One member's baskets": "Everything member 1808 bought",
        "Items bought with whole milk": "A nested query (sub-query)",
        "Average basket size": "Items per basket, on average",
    }

    # The tables a query can read, and their columns.
    QUERY_TABLES = [
        ("members", "member_number"),
        ("items", "id, name"),
        ("transactions", "id, basket_code, member_number, date "
                         "(year first)"),
        ("basket_items", "transaction_id, item_id, quantity"),
    ]

    # How many result rows show at first.
    FIRST_ROWS = 10

    # The padlock beside Read only, a line icon. (st.html
    # does not draw SVG written into the page, so it is a picture.)
    PADLOCK = ('<img alt="" width="12" height="12" style="margin-right:6px" '
               'src="data:image/svg+xml;base64,' + base64.b64encode(
                   b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 '
                   b'24" fill="none" stroke="#1F2A24" stroke-width="2.6" '
                   b'stroke-linecap="round" stroke-linejoin="round"><rect '
                   b'x="5" y="11" width="14" height="10" rx="2"/><path d="M8 '
                   b'11V7a4 4 0 0 1 8 0v4"/></svg>').decode("ascii") + '">')

    # The query box's line numbers: the height of a line
    # and the space above the first, in pixels.
    LINE_HEIGHT = 21.6
    LINE_TOP = 12

    def draw(self):
        """Let the user run their own SELECT queries, read only."""
        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("SQL queries"), width="content")
            # On the right with a padlock.
            st.html('<span class="bi-pill">' + self.PADLOCK
                    + 'Read only</span>', width="content")
        try:
            baskets = self._basket_repository.count_baskets()
            st.html('<p class="bi-context bi-sql-ctx">SELECT queries run '
                    'here, read only, on <b>' + self._number(baskets)
                    + '</b> ' + self._word(baskets, "basket") + ". Baskets "
                    "are changed on the Records page.</p>")
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return

        if st.session_state.get("sql_run_now"):
            # "Use and run" in the pop-up: run the query it put in the box.
            st.session_state["sql_run_now"] = False
            self._run_query(st.session_state["sql_text"])

        query = self._query_panel()
        self._result_panel(query)

    # The query panel

    def _query_panel(self):
        """Show the query box, its title and buttons, and the tables or
        the builder beside it. Returns the text in the box."""
        source = st.session_state.get("sql_from")
        text = st.session_state.get("sql_text", "")
        label = "Your query"
        title = "Write a SELECT query"
        if source == "build":
            label = "Built query"
            title = "Built with the query builder"
            if text != st.session_state.get("sql_built"):
                label = label + " · edited"
        elif source is not None:
            label = "Ready-made query"
            title = source
            if text != self.EXAMPLE_QUERIES[source]:
                label = label + " · edited"
        building = st.session_state.get("sql_building", False)
        with st.container(border=True, key="bi-box-sql-query"):
            controls = self._box_head("sql-query", label, title, (3, 2))
            with controls[0]:
                if source is not None:
                    st.button("Clear", icon=":material/close:",
                              key="sql_clear", type="tertiary",
                              on_click=self._clear)
                if st.button("Find a query", key="sql_find_button"):
                    self._open_finder()
                st.button("Build a query", key="sql_build_button",
                          type="primary" if building else "secondary",
                          on_click=self._toggle_builder)
            if building:
                editor, side = st.columns([2, 1.3], gap="large")
            else:
                editor, side = self._chart_and_side()
            with editor:
                st.html(self._line_numbers(text))
                query = st.text_area(
                    "Query", height=self._box_height(text), key="sql_text",
                    placeholder="Type a SELECT query…",
                    label_visibility="collapsed")
                with st.container(horizontal=True,
                                  horizontal_alignment="distribute",
                                  vertical_alignment="center"):
                    st.caption("Only SELECT queries run here.")
                    if st.button("Run query", type="primary",
                                 key="sql_run"):
                        self._run_query(query)
            with side:
                if building:
                    self._builder_panel()
                else:
                    st.html(self._tables_panel(query))
        return query

    def _box_height(self, text):
        """Return the query box's height in pixels: room for 8 lines, or
        tall enough for every line of a longer query (a built query with
        a WHERE line has 9), so its last line is never hidden."""
        lines = max(1, len(text.split("\n")))
        return max(192, round(self.LINE_TOP * 2 + lines * self.LINE_HEIGHT)
                   + 4)

    def _line_numbers(self, text):
        """Return the style that numbers the query's lines down the left
        of the box: a picture of the numbers behind the
        text, which scrolls with it. Streamlit sends the box's text when
        Ctrl+Enter is pressed or the box is left, so a new line gets its
        number then."""
        lines = max(1, len(text.split("\n")))
        numbers = ""
        for number in range(1, lines + 1):
            numbers = (numbers + '<text x="34" y="'
                       + str(round(self.LINE_TOP + number * self.LINE_HEIGHT
                                   - 6.5, 1))
                       + '" text-anchor="end">' + str(number) + '</text>')
        height = round(self.LINE_TOP * 2 + lines * self.LINE_HEIGHT)
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="44" height="'
               + str(height) + '" font-family="Menlo, Consolas, monospace" '
               'font-size="13.5" fill="#9A9384">' + numbers + '</svg>')
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        return ('<style>.st-key-sql_text textarea { background-image: '
                'url("data:image/svg+xml;base64,' + encoded + '") '
                '!important; }</style>')

    def _tables_panel(self, query):
        """Return the side panel listing the tables, the ones the query
        reads highlighted."""
        used = self._tables_read(query)
        shown = ('<div class="bi-side"><div class="bi-side-t">Tables</div>'
                 '<p class="bi-hint" style="margin:4px 0 8px">Highlighted: '
                 'the tables this query reads.</p>')
        for table, columns in self.QUERY_TABLES:
            mark = ""
            if table in used:
                mark = " on"
            shown = (shown + '<div class="bi-tl' + mark + '"><code>' + table
                     + '</code><small>' + self._name(columns)
                     + '</small></div>')
        return (shown + '<hr><p class="bi-hint">Press <b>Run query</b> to '
                "run it. The result opens below.</p></div>")

    def _tables_read(self, query):
        """Return the tables query names, found as whole words."""
        used = []
        for table, columns in self.QUERY_TABLES:
            if re.search(r"\b" + table + r"\b", query or ""):
                used.append(table)
        return used

    def _clear(self):
        """Empty the box and forget where the query came from."""
        st.session_state["sql_text"] = ""
        st.session_state["sql_from"] = None
        st.session_state["sql_building"] = False

    # The Find a query pop-up

    def _open_finder(self):
        """Open the Find a query pop-up."""
        @st.dialog("Find a query", width="medium")
        def finder():
            """The pop-up's contents, redrawn on their own when clicked."""
            with st.container(key="bi-finder"):
                self._find_pop_up()
        finder()

    def _find_pop_up(self):
        """Show the ready-made queries: a search, the list, and a preview
        of the one picked with "Use this query" and "Use and run"."""
        search = st.text_input(
            "Search", placeholder="Search ready-made queries, e.g. milk or "
            "members", key="sql_find", label_visibility="collapsed",
            icon=":material/search:")
        words = search.lower().strip()
        names = []
        for name in self.EXAMPLE_QUERIES:
            found = (name + " " + self.EXAMPLE_ABOUT[name] + " "
                     + self.EXAMPLE_QUERIES[name]).lower()
            if words in found:
                names.append(name)
        if len(names) == 0:
            st.info("No ready-made query matches. Try another word, or "
                    "build one.")
            return
        listed, preview = st.columns([1, 1.75], gap=None)
        heading = "Popular"
        if words != "":
            heading = (str(len(names)) + " of "
                       + str(len(self.EXAMPLE_QUERIES)))
        picked = listed.radio(
            heading, names, key="sql_pick",
            captions=[self.EXAMPLE_ABOUT[name] for name in names])
        if picked is None:
            picked = names[0]
        with preview.container(key="bi-finder-preview"):
            st.html('<div class="bi-fp-t">' + self._name(picked) + '</div>'
                    '<p class="bi-fp-s">' + self.EXAMPLE_ABOUT[picked]
                    + '</p>')
            st.code(self.EXAMPLE_QUERIES[picked], language=None)
            st.html('<div class="bi-reads">Reads: ' + "".join(
                '<code>' + table + '</code>' for table in
                self._tables_read(self.EXAMPLE_QUERIES[picked])) + '</div>')
            with st.container(horizontal=True, gap="small"):
                if st.button("Use this query", type="primary",
                             key="sql_use"):
                    self._use_example(picked, False)
                if st.button("Use and run ▶", key="sql_use_run"):
                    self._use_example(picked, True)

    def _use_example(self, name, run):
        """Put a ready-made query in the box, close the pop-up, and run
        it if run is True."""
        st.session_state["sql_text"] = self.EXAMPLE_QUERIES[name]
        st.session_state["sql_from"] = name
        st.session_state["sql_building"] = False
        st.session_state["sql_run_now"] = run
        st.rerun()

    # The query builder (a new feature)

    def _toggle_builder(self):
        """Open or close the builder; opening it writes its query."""
        building = not st.session_state.get("sql_building", False)
        st.session_state["sql_building"] = building
        if building:
            self._apply_build()

    # What each of the builder's choices means, shown under it in its
    # list.
    CHOICE_ABOUT = {
        "Baskets": "How many shopping trips",
        "Items bought": "Total quantity, repeats included",
        "Members": "How many different shoppers",
        "Item": "One row per item",
        "Member": "One row per member",
        "Day": "One row per day",
        "Total only": "A single number",
        "One item": "That item only",
        "One member": "That member's baskets",
        "One year": "2014 or 2015",
        "Highest first": "Biggest numbers at the top",
        "Lowest first": "Smallest numbers at the top",
        "In order": "Ignore the count when sorting",
    }

    def _builder_panel(self):
        """Show the builder's choices in the side panel. Each change
        writes the query into the box at once."""
        with st.container(key="bi-sidebox-builder", gap="small"):
            st.html('<div class="bi-side"><div class="bi-side-t">Build a '
                    'query</div></div>')
            first, second = st.columns(2)
            with first:
                self._choice("Count", "qb_count", list(QueryBuilder.COUNTS))
            with second:
                self._choice("For each", "qb_group",
                             list(QueryBuilder.GROUPS))
            only, value = st.columns(2)
            with only:
                chosen = self._choice("Only include", "qb_only",
                                      QueryBuilder.ONLY)
            with value:
                self._builder_value(chosen)
            group = st.session_state.get("qb_group", "Item")
            if QueryBuilder.GROUPS[group] is not None:
                sort, rows = st.columns(2)
                with sort:
                    self._choice("Sort", "qb_sort", QueryBuilder.SORTS,
                                 lambda option: (
                                     self._builder.order_name(group)
                                     if option == "In order" else option))
                with rows:
                    st.html('<div class="bi-choice-l">Rows</div>')
                    st.number_input("Rows", min_value=1,
                                    max_value=QueryBuilder.MOST_ROWS,
                                    value=self.FIRST_ROWS, step=1,
                                    key="qb_rows",
                                    label_visibility="collapsed",
                                    on_change=self._apply_build)
            problem = st.session_state.get("sql_build_problem")
            if problem is not None:
                st.error(self._plain(problem))
            else:
                choices = self._builder_choices()
                st.html('<div class="bi-sum">'
                        + self._name(self._builder.summary(*choices))
                        + '</div>')
            st.caption("The query box updates as you choose.")

    def _choice(self, label, key, options, shown=str, about=None):
        """Show one of the builder's choices: a
        box with the chosen option that opens a list, each option with a
        short line under it saying what it means. Returns the option
        chosen. (Streamlit's own drop-down list has no room for the
        line, so the list is a radio inside a pop-out.)"""
        if about is None:
            about = self.CHOICE_ABOUT
        chosen = st.session_state.get(key, options[0])
        if chosen not in options:
            chosen = options[0]
            st.session_state[key] = chosen
        st.html('<div class="bi-choice-l">' + label + '</div>')
        with st.container(key="bi-choice-" + key):
            with st.popover(shown(chosen), width="stretch"):
                st.radio(label, options, key=key, format_func=shown,
                         captions=[about.get(option, "")
                                   for option in options],
                         label_visibility="collapsed",
                         on_change=self._apply_build)
        return st.session_state.get(key, chosen)

    def _builder_value(self, chosen):
        """Show the box for the item, member or year to include."""
        if chosen == "One item":
            st.html('<div class="bi-choice-l">Which item?</div>')
            st.selectbox("Which item?", self._item_names(), index=None,
                         placeholder="Choose an item", key="qb_item",
                         label_visibility="collapsed",
                         on_change=self._apply_build)
        elif chosen == "One member":
            st.html('<div class="bi-choice-l">Which member?</div>')
            st.text_input("Which member?", placeholder="1000 to 9999",
                          key="qb_member", label_visibility="collapsed",
                          on_change=self._apply_build)
        elif chosen == "One year":
            years = self._years()
            if len(years) == 0:
                return
            about = {}
            for year in years:
                about[year] = self._count(years[year], "basket")
            self._choice("Which year?", "qb_year", list(years), about=about)
        else:
            st.html('<div class="bi-choice-l">Value</div>')
            st.text_input("Value", value="", disabled=True,
                          placeholder="–", key="qb_none",
                          label_visibility="collapsed")

    def _builder_choices(self):
        """Return the builder's choices, in the order QueryBuilder takes
        them: count, group, only, value, sort, rows."""
        only = st.session_state.get("qb_only", "Everything")
        value = None
        if only == "One item":
            value = st.session_state.get("qb_item")
        elif only == "One member":
            value = st.session_state.get("qb_member")
        elif only == "One year":
            value = st.session_state.get("qb_year")
            if value is None:
                # The first year until another is chosen, so the query
                # is written as soon as One year is picked.
                years = list(self._years())
                if len(years) > 0:
                    value = years[0]
                    st.session_state["qb_year"] = value
        return (st.session_state.get("qb_count", "Baskets"),
                st.session_state.get("qb_group", "Item"), only, value,
                st.session_state.get("qb_sort", "Highest first"),
                st.session_state.get("qb_rows", self.FIRST_ROWS))

    def _apply_build(self):
        """Write the builder's query into the box, or keep why it cannot
        be written."""
        choices = self._builder_choices()
        reason = self._builder.check(choices[0], choices[1], choices[2],
                                     choices[3], choices[5])
        st.session_state["sql_build_problem"] = reason
        if reason is not None:
            return
        query = self._builder.build(*choices)
        st.session_state["sql_text"] = query
        st.session_state["sql_built"] = query
        st.session_state["sql_from"] = "build"

    def _item_names(self):
        """Return every item's name, A to Z, for the builder."""
        try:
            result = self._basket_repository.run_select(
                "SELECT name FROM items ORDER BY name")
        except (BasketRepositoryError, DatabaseManagerError):
            return []
        return [row[0] for row in result["rows"]]

    def _years(self):
        """Return the years that have baskets, each with how many
        baskets it has, in order, for the builder."""
        try:
            result = self._basket_repository.run_select(
                "SELECT date, COUNT(*) AS baskets FROM transactions "
                "GROUP BY date ORDER BY date")
        except (BasketRepositoryError, DatabaseManagerError):
            return {}
        years = {}
        for date, baskets in result["rows"]:
            years[date[:4]] = years.get(date[:4], 0) + baskets
        return years

    # The result

    def _result_panel(self, query):
        """Show the last result under the query that made it: once the
        box is changed or emptied, the old result is not shown."""
        result = st.session_state.get("sql_result")
        if result is None or st.session_state.get("sql_query") != query:
            return
        names = self._column_names(result["columns"])
        table = []
        for row in result["rows"]:
            line = {}
            for number in range(len(names)):
                line[names[number]] = row[number]
            table.append(line)
        # A result with no rows still has its headings in the file.
        download = table
        if len(table) == 0:
            download = {}
            for name in names:
                download[name] = []
        rows_found = len(table)
        with st.container(border=True, key="bi-box-sql-result"):
            controls = self._box_head(
                "sql-result", "Result",
                st.session_state.get("sql_result_name", "Your query"),
                (2, 3))
            shown = table
            if rows_found > self.FIRST_ROWS:
                with controls[0]:
                    rows = self._rows_control("sql_rows", rows_found,
                                              self.FIRST_ROWS)
                shown = table[:rows]
            with controls[1]:
                self._download_button(download, "sql result", False, "CSV")
            left, side = self._chart_and_side()
            with left:
                if len(table) == 0:
                    st.html('<div class="bi-tablebox"><table class="bi-table">'
                            '<tr>' + "".join('<th>' + self._name(name)
                                             + '</th>' for name in names)
                            + '</tr></table></div>')
                else:
                    self._table(shown, commas=False)
            if result["more"]:
                found = ("more than " + self._number(rows_found))
                note = ["The first " + self._number(rows_found) + " rows; "
                        "the query gives more. Add a WHERE or a LIMIT to see "
                        "the rest."]
            else:
                found = self._number(rows_found)
                note = []
            side.html(self._panel(
                "Rows returned", found, self._word(rows_found, "row"), [
                    ("Columns", str(len(names))),
                    ("Showing", self._number(len(shown)) + " of "
                     + self._number(rows_found)),
                    ("Tables read",
                     ", ".join(self._tables_read(query)) or "none")],
                note, "Run read only: a query here cannot change any "
                "basket. The CSV holds every row."))
            st.caption(self._count(rows_found, "row") if not result["more"]
                       else "The first " + self._number(rows_found)
                       + " rows; the query gives more.")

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

    def _run_query(self, query):
        """Check and run query, keep its result, and log it.

        An item name copied from the page carries the zero-width space
        and word joiner ScreenPart._plain adds (not seen); they are taken out
        before the query is checked and run, so the name matches the
        one stored.
        """
        st.session_state["sql_result"] = None
        # The box's own text is kept, so the result stays shown under it.
        typed = query
        query = query.replace("\u200b", "").replace("\u2060", "")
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
        source = st.session_state.get("sql_from")
        name = "Your query"
        if source == "build":
            name = "Built query"
        elif source is not None:
            name = source
        st.session_state["sql_result_name"] = name
        # A new result starts again at the first rows shown.
        st.session_state.pop("sql_rows", None)
        # The whole query on one line (the log keeps it in
        # full), and how many rows it gave.
        short = " ".join(query.split())
        rows = self._count(len(result["rows"]), "row")
        if result["more"]:
            rows = "more than " + rows
        self._log(ActivityLogger.SQL_RUN, short + " (" + rows + ")")

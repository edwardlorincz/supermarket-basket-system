"""The Records page: every basket in a table, filtered by the Filters
bar, with the chosen basket beside it to update or delete. Adding and
updating are done by BasketForm. A switch shows the same records one
line per item instead: the cleaned records as they are stored.

Redesigned in build log entry 265 from the agreed mockup (build notes 20
and 21). Look only: adding, updating and deleting work as before. The
title row has Filters and Add basket, a line under it says which
baskets are shown, and a search box filters by a member number or an
item. One white panel holds the table, Rows to show and CSV, with a
cream side panel that explains the view or shows the chosen basket.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLoggerError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page


class RecordsPage(Page):
    """Shows the baskets and the selected one."""

    def __init__(self, activity_logger, report_exporter, basket_repository,
                 filters_bar, basket_form, input_validator=None):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._basket_repository = basket_repository
        self._filters = filters_bar
        self._form = basket_form
        self._input_validator = input_validator

    TITLE = "Records"

    # The two ways of showing the records. Baskets is where baskets are
    # changed; Basket lines only shows them (build log entry 207).
    BASKETS = "Baskets"
    LINES = "Basket lines"

    # How many rows show at first.
    FIRST_ROWS = 10

    def draw(self):
        """Show the baskets, the filters and the three basket actions."""
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
        ):
            st.title(self._page_title("Records"), width="content")
            # The two buttons sit together on the right of the title.
            with st.container(horizontal=True, horizontal_alignment="right",
                              vertical_alignment="center"):
                self._filters.button()
                if st.button(
                    "Add basket",
                    type="primary",
                    icon=":material/add:",
                    width="content",
                ):
                    self._form.open(None)

        try:
            baskets = self._basket_repository.find_baskets(
                st.session_state["filter"]
            )
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        st.caption(self._context(baskets))

        # Always there, so the rest of the page keeps its place whether
        # or not there is something to say.
        with st.container():
            if st.session_state["notice"] is not None:
                st.success(self._plain(st.session_state["notice"]))
                st.session_state["notice"] = None

        self._filters.chips()
        with st.container(horizontal=True, vertical_alignment="center",
                          horizontal_alignment="distribute",
                          key="bi-records-row"):
            view = st.radio("Show", [self.BASKETS, self.LINES],
                            horizontal=True, key="records_view",
                            label_visibility="collapsed")
            self._search()

        if len(baskets) == 0:
            if st.session_state["filter"].is_empty():
                st.info("There are no baskets in the database.")
            else:
                st.info("No baskets pass these filters.")
            return

        if view == self.LINES:
            self._show_lines(baskets)
            return
        self._show_baskets(baskets)

    def _context(self, baskets):
        """Return the line under the title: how many baskets are shown,
        and which, such as "Showing only the 12 baskets that contain
        whole milk"."""
        members = set()
        for basket in baskets:
            members.add(basket["member_number"])
        current = st.session_state["filter"]
        if current.is_empty():
            return (self._count(len(baskets), "basket") + " from "
                    + self._count(len(members), "member") + ", newest first.")
        return ("Showing only the " + self._count(len(baskets), "basket")
                + " " + self._what(current) + ", from "
                + self._count(len(members), "member") + ".")

    # The search: a member number or an item (build note 21)

    def _search(self):
        """Show the search box: pick an item (most bought first) or type
        a member number, and the page is filtered by it."""
        counts = self._item_counts()
        names = list(counts)
        st.selectbox(
            "Filter by a member number or item", names, index=None,
            placeholder="Filter by a member number or item",
            format_func=lambda name: (
                name + " · " + self._count(counts[name], "basket")
                if name in counts else name),
            accept_new_options=True, key="records_search",
            on_change=self._searched, label_visibility="collapsed",
            width=360)

    def _searched(self):
        """Filter by what was picked or typed in the search box (its
        callback): a member number, or an item's name."""
        text = st.session_state["records_search"]
        st.session_state["records_search"] = None
        if text is None or str(text).strip() == "":
            return
        text = str(text).strip()
        current = st.session_state["filter"]
        if text.isdigit():
            reason = None
            if self._input_validator is not None:
                reason = self._input_validator.check_member_number(text)
            if reason is not None:
                st.session_state["filter_problems"].append(
                    reason + ". Member numbers have 4 digits, 1000 to 9999")
                return
            chosen = self._with(current, member_number=int(text))
        else:
            # An item's name as stored, found whatever its capitals.
            found = None
            for name in self._item_counts():
                if name.lower() == text.lower():
                    found = name
            if found is None:
                st.session_state["filter_problems"].append(
                    "No item is called '" + text + "'. Pick one from the "
                    "list, or type a member number")
                return
            chosen = self._with(current, item=found)
        st.session_state["filter"] = chosen
        st.session_state["filters_version"] += 1
        st.session_state["table_version"] += 1

    def _item_counts(self):
        """Return every item with how many baskets hold it, most bought
        first, for the search list."""
        try:
            result = self._basket_repository.run_select(
                "SELECT items.name, COUNT(*) AS baskets\n"
                "FROM basket_items\n"
                "INNER JOIN items ON items.id = basket_items.item_id\n"
                "GROUP BY items.name\n"
                "ORDER BY baskets DESC, items.name")
        except (BasketRepositoryError, DatabaseManagerError):
            return {}
        counts = {}
        for name, baskets in result["rows"]:
            counts[name] = baskets
        return counts

    # The Baskets view

    def _show_baskets(self, baskets):
        """Show one row per basket, newest first, with the side panel
        explaining the view or showing the basket clicked."""
        rows = []
        for basket in baskets:
            rows.append({
                "Basket": basket["basket_code"],
                "Member": str(basket["member_number"]),
                "Date": basket["date"],
                "Items": len(basket["items"]),
                "Contents": self._contents(basket),
            })
        current = st.session_state["filter"]
        label = "Baskets"
        heading = "Newest baskets first"
        if not current.is_empty():
            label = "Filtered baskets"
            heading = self._capital("baskets " + self._what(current))
        # The table remembers which row was clicked under its key, so the
        # side panel can be chosen before the table is drawn.
        table_key = "records_table_" + str(st.session_state["table_version"])
        chosen = None
        if table_key in st.session_state:
            # A click on any cell chooses its row's basket (build note
            # 20): a cell is kept as (row, column name).
            picked = st.session_state[table_key]["selection"]["cells"]
            if len(picked) == 1 and picked[0][0] < len(baskets):
                chosen = baskets[picked[0][0]]
        with st.container(border=True, key="bi-box-records"):
            controls = self._box_head("records", label, heading, (2, 3))
            shown = rows
            if len(rows) > self.FIRST_ROWS:
                with controls[0]:
                    count = self._rows_control("records_rows", len(rows),
                                               self.FIRST_ROWS)
                shown = rows[:count]
            with controls[1]:
                self._download_button(rows, "baskets", True, "CSV")
            left, side = self._chart_and_side()
            with left:
                st.dataframe(
                    shown, hide_index=True, width="stretch",
                    height=(len(shown) + 1) * 35 + 3,
                    on_select="rerun", selection_mode="single-cell",
                    key=table_key,
                    column_config={
                        "Contents": st.column_config.ListColumn(),
                    })
                st.caption("Click anywhere on a basket to see its items. "
                           "Click a heading to sort.")
            with side:
                if chosen is None:
                    self._baskets_panel(baskets)
                else:
                    self._show_basket(chosen)

    def _baskets_panel(self, baskets):
        """Show what the Baskets view is, beside the table."""
        members = set()
        newest = None
        for basket in baskets:
            members.add(basket["member_number"])
            if newest is None or basket["date"] > newest:
                newest = basket["date"]
        st.html(self._panel(
            "Baskets", self._number(len(baskets)),
            "One row for each shopping trip: one member on one day.", [
                ("Members", self._number(len(members))),
                ("Newest", self._when(newest))], [],
            "Click a basket to see its items, then update or delete it. "
            "Use Add basket at the top for a new one."))

    def _contents(self, basket):
        """Return a basket's items as a list, such as ["beef", "milk x2"],
        each shown as a small chip."""
        names = []
        for line in basket["items"]:
            if line["quantity"] > 1:
                names.append(line["item"] + " x" + str(line["quantity"]))
            else:
                names.append(line["item"])
        return names

    def _show_basket(self, basket):
        """Show the chosen basket in the side panel: its items, Update,
        Delete and Close."""
        rows = []
        for line in basket["items"]:
            rows.append((self._name(line["item"]),
                         "× " + str(line["quantity"])))
        panel = self._panel(
            "Basket", self._name(basket["basket_code"]),
            "Member " + str(basket["member_number"]) + " · "
            + self._when(basket["date"]), rows, [],
            "Click the basket again to go back.")

        def buttons():
            with st.container(horizontal=True, gap="small"):
                if st.button("Update", icon=":material/edit:",
                             width="content"):
                    self._form.open(basket)
                if st.button("Delete", icon=":material/delete:",
                             width="content"):
                    ask = st.dialog("Delete basket")(self._delete_pop_up)
                    ask(basket)
                if st.button("Close", icon=":material/close:",
                             type="tertiary", width="content"):
                    # A new table, so no basket is selected.
                    st.session_state["table_version"] += 1
                    st.rerun()

        self._side_with_buttons("basket", panel, buttons)

    def _delete_pop_up(self, basket):
        """Ask before deleting a basket; delete only if Confirm is pressed."""
        st.write(
            "This removes basket " + basket["basket_code"] + " and its "
            + self._count(len(basket["items"]), "item")
            + ". It cannot be undone."
        )
        confirm_column, cancel_column = st.columns(2)
        if confirm_column.button("Confirm", type="primary", width="stretch"):
            notice = "Basket " + basket["basket_code"] + " was deleted."
            try:
                self._basket_repository.delete_basket(basket["basket_code"])
            except (BasketRepositoryError, DatabaseManagerError) as error:
                st.error(self._plain(str(error)))
                return
            except ActivityLoggerError as error:
                # The basket is deleted; only the log line is missing.
                notice = notice + " " + str(error) + "."
                self._log_failed(error)
            self._basket_was_changed(notice)
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    # The Basket lines view

    def _show_lines(self, baskets):
        """Show one row per basket line: the cleaned records as stored.

        The baskets are in the same order as the Baskets view, and each
        basket's items in name order. Only shown, not changed: a change
        is made to a whole basket, in the Baskets view.
        """
        rows = []
        bought = 0
        for basket in baskets:
            for line in basket["items"]:
                rows.append({
                    "Basket": basket["basket_code"],
                    "Member": str(basket["member_number"]),
                    "Date": basket["date"],
                    "Item": line["item"],
                    "Quantity": line["quantity"],
                })
                bought = bought + line["quantity"]
        current = st.session_state["filter"]
        label = "Basket lines"
        heading = "Every basket line, as stored"
        if not current.is_empty():
            label = "Filtered basket lines"
            heading = self._capital("lines of the baskets "
                                    + self._what(current))
        with st.container(border=True, key="bi-box-lines"):
            controls = self._box_head("lines", label, heading, (2, 3))
            shown = rows
            if len(rows) > self.FIRST_ROWS:
                with controls[0]:
                    count = self._rows_control("lines_rows", len(rows),
                                               self.FIRST_ROWS)
                shown = rows[:count]
            with controls[1]:
                self._download_button(rows, "basket lines", True, "CSV")
            left, side = self._chart_and_side()
            with left:
                st.dataframe(shown, hide_index=True, width="stretch",
                             height=(len(shown) + 1) * 35 + 3)
                if current.is_empty():
                    st.caption(self._count(len(rows), "basket line") + " in "
                               + self._count(len(baskets), "basket") + ".")
                else:
                    passes = " that pass the filters: "
                    if len(baskets) == 1:
                        passes = " that passes the filters: "
                    st.caption(
                        "Every line of the "
                        + self._count(len(baskets), "basket") + passes
                        + self._count(len(rows), "basket line") + "."
                    )
            side.html(self._panel(
                "Basket lines", self._number(len(rows)),
                "One row for each item in a basket, as stored.", [
                    ("Items bought", self._number(bought)),
                    ("Baskets", self._number(len(baskets)))], [],
                "Only shown here: baskets are changed in the Baskets "
                "view."))

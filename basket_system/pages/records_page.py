"""The Records page: every basket in a table, filtered by the Filters
bar, with the chosen basket beside it to update or delete. Adding and
updating are done by BasketForm. A switch shows the same records one
line per item instead: the cleaned records as they are stored.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLoggerError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page


class RecordsPage(Page):
    """Shows the baskets and the selected one."""

    def __init__(self, activity_logger, report_exporter, basket_repository,
                 filters_bar, basket_form):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._basket_repository = basket_repository
        self._filters = filters_bar
        self._form = basket_form

    TITLE = "Records"

    # The two ways of showing the records. Baskets is where baskets are
    # changed; Basket lines only shows them (build log entry 207).
    BASKETS = "Baskets"
    LINES = "Basket lines"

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

        # Always there, so the rest of the page keeps its place whether
        # or not there is something to say.
        with st.container():
            if st.session_state["notice"] is not None:
                st.success(self._plain(st.session_state["notice"]))
                st.session_state["notice"] = None

        self._filters.chips()
        view = st.radio("Show", [self.BASKETS, self.LINES], horizontal=True,
                        key="records_view")
        try:
            baskets = self._basket_repository.find_baskets(
                st.session_state["filter"]
            )
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return

        if len(baskets) == 0:
            if st.session_state["filter"].is_empty():
                st.info("There are no baskets in the database.")
            else:
                st.info("No baskets pass these filters.")
            return

        if view == self.LINES:
            with st.container(border=True):
                self._show_lines(baskets)
            return

        # The table remembers which cell was clicked under its key, so
        # the layout can be chosen before the table is drawn. A cell is
        # given as (row, column name); its row is the selected basket.
        table_key = "records_table_" + str(st.session_state["table_version"])
        chosen_rows = []
        if table_key in st.session_state:
            for cell in st.session_state[table_key]["selection"]["cells"]:
                chosen_rows.append(cell[0])

        # The table is always drawn the same way inside the first
        # column. Streamlit then treats it as the same table when the
        # panel appears, so it stays scrolled where the user left it.
        if len(chosen_rows) == 1:
            table_column, basket_column = st.columns([1.7, 1])
            with basket_column:
                self._show_basket(baskets[chosen_rows[0]])
        else:
            table_column = st.columns(1)[0]
        with table_column.container(border=True):
            self._show_table(baskets, table_key)

    def _show_table(self, baskets, table_key):
        """Show one row per basket. Clicking a row selects that basket."""
        rows = []
        for basket in baskets:
            rows.append({
                "Basket": basket["basket_code"],
                "Member": str(basket["member_number"]),
                "Date": basket["date"],
                "Items": len(basket["items"]),
                "Contents": self._contents(basket),
            })

        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            height=self._table_height(len(rows)),
            on_select="rerun",
            selection_mode="single-cell",
            key=table_key,
        )
        st.caption(
            self._count(len(baskets), "basket")
            + ". Click a basket to see its items."
        )
        self._download_button(rows, "baskets", True)

    def _show_lines(self, baskets):
        """Show one row per basket line: the cleaned records as stored.

        The baskets are in the same order as the Baskets view, and each
        basket's items in name order. Only shown, not changed: a change
        is made to a whole basket, in the Baskets view.
        """
        rows = []
        for basket in baskets:
            for line in basket["items"]:
                rows.append({
                    "Basket": basket["basket_code"],
                    "Member": str(basket["member_number"]),
                    "Date": basket["date"],
                    "Item": line["item"],
                    "Quantity": line["quantity"],
                })
        st.dataframe(rows, hide_index=True, width="stretch",
                     height=self._table_height(len(rows)))
        if st.session_state["filter"].is_empty():
            st.caption(self._count(len(rows), "basket line") + " in "
                       + self._count(len(baskets), "basket") + ".")
        else:
            passes = " that pass the filters: "
            if len(baskets) == 1:
                passes = " that passes the filters: "
            st.caption(
                "Every line of the " + self._count(len(baskets), "basket")
                + passes + self._count(len(rows), "basket line") + "."
            )
        st.caption("Baskets are changed in the Baskets view.")
        self._download_button(rows, "basket lines", True)

    def _contents(self, basket):
        """Return a basket's items on one line, such as "beef, milk x2"."""
        names = []
        for line in basket["items"]:
            if line["quantity"] > 1:
                names.append(line["item"] + " x" + str(line["quantity"]))
            else:
                names.append(line["item"])
        return ", ".join(names)

    def _show_basket(self, basket):
        """Show the selected basket: its items, Update, Delete and Close."""
        with st.container(border=True):
            with st.container(
                horizontal=True, horizontal_alignment="distribute"
            ):
                st.markdown(
                    "**Basket " + basket["basket_code"] + "**  \n"
                    "Member " + str(basket["member_number"]) + " on "
                    + basket["date"]
                )
                if st.button(
                    "Close", icon=":material/close:", type="tertiary",
                    width="content",
                ):
                    # A new table, so no basket is selected.
                    st.session_state["table_version"] += 1
                    st.rerun()

            lines = []
            for line in basket["items"]:
                lines.append(
                    {"Item": line["item"], "Quantity": line["quantity"]}
                )
            st.dataframe(lines, hide_index=True, width="stretch")

            with st.container(horizontal=True):
                if st.button(
                    "Update", icon=":material/edit:", width="content"
                ):
                    self._form.open(basket)
                if st.button(
                    "Delete", icon=":material/delete:", width="content"
                ):
                    ask = st.dialog("Delete basket")(self._delete_pop_up)
                    ask(basket)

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

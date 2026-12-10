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
                    self._open_form(None)

        try:
            baskets = self._basket_repository.find_baskets(
                st.session_state["filter"]
            )
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        st.html('<p class="bi-context">' + self._context(baskets) + '</p>')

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
        # The numbers bold, as in the mockup.
        shown_baskets = ("<b>" + self._number(len(baskets)) + "</b> "
                         + self._word(len(baskets), "basket"))
        shown_members = ("<b>" + self._number(len(members)) + "</b> "
                         + self._word(len(members), "member"))
        if current.is_empty():
            return shown_baskets + " from " + shown_members + "."
        return ("Showing only the " + shown_baskets + " "
                + self._name(self._what(current)) + ", from "
                + shown_members + ".")

    # The search: a member number or an item (build note 21)

    def _search(self):
        """Show the search box: pick an item (most bought first) or type
        a member number, and the page is filtered by it."""
        counts = self._item_counts()
        names = list(counts)
        labels = self._search_labels(counts)
        st.selectbox(
            "Filter by a member number or item", names, index=None,
            placeholder="Filter by a member number or item",
            format_func=lambda name: labels.get(name, name),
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
        """Show one row per basket, newest first or in the order of the
        heading clicked, with the side panel explaining the view or
        showing the basket clicked."""
        baskets = self._sorted(baskets)
        rows = []
        for basket in baskets:
            rows.append({
                "Basket": basket["basket_code"],
                "Member": str(basket["member_number"]),
                "Date": basket["date"],
                "Items": len(basket["items"]),
                "Contents": ", ".join(self._contents(basket)),
            })
        current = st.session_state["filter"]
        label = "Baskets"
        column, down = st.session_state.get("records_sort", ("Date", True))
        heading = self.SORT_TITLES[(column, down)]
        if not current.is_empty():
            label = "Filtered baskets"
            heading = self._capital("baskets " + self._what(current))
        chosen = None
        code = self._chosen_code()
        if code is not None:
            for basket in baskets:
                if basket["basket_code"] == code:
                    chosen = basket
        with st.container(border=True, key="bi-box-records"):
            controls = self._box_head("records", label, heading, (2, 3))
            start, count = self._page_controls(controls[0], "records_rows",
                                               len(rows))
            with controls[1]:
                self._download_button(rows, "baskets", True, "CSV")
            form = self._open_form_code()
            if form is not False:
                # The form needs a wider panel (build note 20).
                left, side = st.columns([2.2, 1.3], gap="large")
            else:
                # The mockup's proportions: the table 836 px, the side
                # panel 280 px.
                left, side = st.columns([836, 280], gap="small")
            with left:
                self._basket_rows(baskets[start:start + count], start, code)
                self._pager("records_rows", start, count, len(rows),
                            "Baskets")
            with side:
                if form is not False:
                    self._form_panel(form)
                elif chosen is None:
                    self._baskets_panel(baskets)
                else:
                    self._show_basket(chosen)

    # The table, drawn as the mockup's: plain rows on the white panel,
    # no lines between the columns, the items as small chips. Each row
    # holds a button that cannot be seen and covers the whole row, so a
    # click anywhere on it chooses the basket and the whole row turns
    # green (build log entry 267). A Streamlit table can only be clicked
    # cell by cell, with lines between its columns. Each row needs its
    # own button, so at most MOST_ROWS rows are drawn at once, and
    # Previous and Next move through the rest.
    MOST_ROWS = 100
    COLUMNS = ["Basket", "Member", "Date", "Items", "Contents"]

    # The headings that sort the table when clicked (build log entry
    # 291), as the mockup, and what each sorts by. The table starts in
    # the repository's order: newest date first, then member number.
    SORTS = {
        "Basket": lambda basket: basket["basket_code"],
        "Member": lambda basket: basket["member_number"],
        "Date": lambda basket: basket["date"],
        "Items": lambda basket: len(basket["items"]),
    }

    # The table's title for each order.
    SORT_TITLES = {
        ("Date", True): "Newest baskets first",
        ("Date", False): "Oldest baskets first",
        ("Basket", False): "Baskets by code, A to Z",
        ("Basket", True): "Baskets by code, Z to A",
        ("Member", False): "Baskets by member, lowest number first",
        ("Member", True): "Baskets by member, highest number first",
        ("Items", False): "Smallest baskets first",
        ("Items", True): "Largest baskets first",
    }

    def _sort(self, column):
        """Sort by column, or turn the order round if it is sorted by it
        already (each heading's callback). A new column starts in
        ascending order, except Date, which starts newest first; the
        table goes back to its first page."""
        old, down = st.session_state.get("records_sort", ("Date", True))
        if column == old:
            st.session_state["records_sort"] = (column, not down)
        else:
            st.session_state["records_sort"] = (column, column == "Date")
        st.session_state.pop("records_rows_start", None)

    def _sorted(self, baskets):
        """Return the baskets in the order chosen. Python's sort keeps
        baskets with the same value in their order (newest first)."""
        column, down = st.session_state.get("records_sort", ("Date", True))
        if column == "Date" and down:
            return baskets
        return sorted(baskets, key=self.SORTS[column], reverse=down)

    def _chosen_code(self):
        """Return the code of the basket chosen in this table, or None.

        A change of filter or a saved change makes a new table (its
        version goes up), and then no basket is chosen."""
        chosen = st.session_state.get("records_chosen")
        if chosen is None:
            return None
        if chosen["version"] != st.session_state["table_version"]:
            return None
        return chosen["code"]

    def _choose(self, code):
        """Choose the basket clicked, or go back if it was chosen already
        (each row's button's callback)."""
        if self._chosen_code() == code:
            code = None
        st.session_state["records_chosen"] = {
            "version": st.session_state["table_version"], "code": code}

    def _close(self):
        """Go back to the view's panel (the ✕ button's callback)."""
        st.session_state["records_chosen"] = None

    def _basket_rows(self, baskets, start, chosen):
        """Draw the baskets as rows, each one clickable."""
        with st.container(gap=None, key="bi-rec-table"):
            self._draw_rows(baskets, start, chosen)

    def _draw_rows(self, baskets, start, chosen):
        """Draw the heading and the rows (see _basket_rows)."""
        column, down = st.session_state.get("records_sort", ("Date", True))
        heads = ""
        for name in self.COLUMNS:
            if name not in self.SORTS:
                heads = heads + '<span>' + name + '</span>'
                continue
            mark = "↕"
            place = ""
            if name == column:
                mark = "↓" if down else "↑"
                place = "on"
            if name == "Items":
                place = place + " n"
            heads = (heads + '<span class="' + place.strip() + '">' + name
                     + '<i>' + mark + '</i></span>')
        # The headings, with a button that cannot be seen over each one
        # that can sort the table.
        with st.container(gap=None, key="bi-rec-headbox"):
            st.html('<div class="bi-rec bi-rec-head">' + heads + '</div>')
            with st.container(horizontal=True, gap=None,
                              key="bi-rec-sorts"):
                for name in self.COLUMNS:
                    if name in self.SORTS:
                        st.button("Sort by " + name.lower(),
                                  key="records_sort_" + name.lower(),
                                  on_click=self._sort, args=(name,))
        for number in range(len(baskets)):
            basket = baskets[number]
            code = basket["basket_code"]
            mark = ""
            if code == chosen:
                mark = " on"
            chips = "".join('<i>' + self._name(item) + '</i>'
                            for item in self._contents(basket))
            with st.container(key="bi-rec-row-" + str(start + number)):
                st.html('<div class="bi-rec' + mark + '"><span>' + code
                        + '</span><span>' + str(basket["member_number"])
                        + '</span><span>' + basket["date"]
                        + '</span><span class="n">'
                        + str(len(basket["items"]))
                        + '</span><span class="c">' + chips + '</span></div>')
                st.button("Open basket " + code, key="rec_open_" + code,
                          on_click=self._choose, args=(code,))

    def _page_controls(self, place, key, total):
        """Show Rows to show (up to MOST_ROWS) in place, and return the
        first row shown and how many are shown."""
        most = min(total, self.MOST_ROWS)
        count = most
        if total > self.FIRST_ROWS:
            with place:
                count = self._rows_control(key, most, self.FIRST_ROWS)
        start = 0
        kept = st.session_state.get(key + "_start")
        if kept is not None and kept[0] == st.session_state["table_version"]:
            start = kept[1]
        if start >= total:
            start = 0
        return start, count

    def _pager(self, key, start, count, total, what):
        """Show which rows these are, and Previous and Next."""
        last = min(start + count, total)
        with st.container(horizontal=True, vertical_alignment="center",
                          gap="small", key="bi-pager-" + key):
            st.caption(what + " " + self._number(start + 1) + " to "
                       + self._number(last) + " of " + self._number(total)
                       + ". Click a heading to sort, or anywhere on a "
                       "basket to see its items."
                       if what == "Baskets" else
                       what + " " + self._number(start + 1) + " to "
                       + self._number(last) + " of "
                       + self._number(total) + ".")
            if total > count:
                st.button("Previous", icon=":material/arrow_back:",
                          key=key + "_previous", disabled=start == 0,
                          on_click=self._move, args=(key, start - count))
                st.button("Next", icon=":material/arrow_forward:",
                          key=key + "_next", disabled=last >= total,
                          on_click=self._move, args=(key, start + count))

    def _move(self, key, start):
        """Show the rows from start (Previous and Next's callback)."""
        st.session_state[key + "_start"] = (
            st.session_state["table_version"], max(start, 0))

    def _baskets_panel(self, baskets):
        """Show what the Baskets view is, beside the table."""
        members = set()
        newest = None
        for basket in baskets:
            members.add(basket["member_number"])
            if newest is None or basket["date"] > newest:
                newest = basket["date"]
        # As the mockup: what a row is, then the three counts as rows.
        st.html('<div class="bi-side"><div class="bi-side-t">Baskets</div>'
                '<p class="bi-side-p">One row for each shopping trip: one '
                'member on one day.</p><hr><div class="bi-row"><span>Baskets'
                '</span><b>' + self._number(len(baskets)) + '</b></div>'
                '<div class="bi-row"><span>Members</span><b>'
                + self._number(len(members)) + '</b></div><div class="bi-row">'
                '<span>Newest</span><b>' + self._when(newest) + '</b></div>'
                '<hr><p class="bi-hint">Click a basket to see its items, then '
                'update or delete it. Use Add basket at the top for a new '
                'one.</p></div>')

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

    # The Add and Update form, in the side panel (build note 20)

    def _open_form(self, basket):
        """Open the form in the side panel: empty to add a basket (basket
        is None), filled in to update one. Its row stays chosen."""
        self._form._prepare(basket)
        code = None
        if basket is not None:
            code = basket["basket_code"]
            st.session_state["records_chosen"] = {
                "version": st.session_state["table_version"], "code": code}
        st.session_state["records_form"] = {
            "version": st.session_state["table_version"], "code": code}
        if basket is None:
            # Add basket is in the title row, drawn before the switch, so
            # the page can still move to Baskets, where the form shows.
            st.session_state["records_view"] = self.BASKETS
        st.rerun()

    def _open_form_code(self):
        """Return the code of the basket the open form updates, None if
        it adds one, or False if no form is open. A saved change makes a
        new table (its version goes up), which closes the form."""
        form = st.session_state.get("records_form")
        if form is None or form["version"] != st.session_state[
                "table_version"]:
            return False
        return form["code"]

    def _close_form(self):
        """Close the form (its ✕ and Cancel)."""
        st.session_state["records_form"] = None

    def _form_panel(self, code):
        """Show the form in the cream side panel, with its title and ✕."""
        with st.container(key="bi-sidebox-form", gap="small"):
            label = "Add basket"
            title = "A new basket"
            if code is not None:
                label = "Update basket"
                title = code
            st.button("Close", icon=":material/close:", key="form_close",
                      type="tertiary", help="Close the form",
                      on_click=self._close_form)
            st.html('<div class="bi-sec-head"><div class="bi-k">' + label
                    + '</div><h2 class="bi-form-t">' + self._name(title)
                    + '</h2></div>')
            # Drawn as a fragment, as in the pop-up it replaces: adding or
            # removing an item line redraws only the form.
            st.fragment(self._form._basket_form)(code)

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
            """The basket's Update and Delete buttons, or the delete
            pop-up once Delete has been pressed."""
            if self._deleting(basket["basket_code"]):
                self._delete_pop_up(basket)
                return
            with st.container(horizontal=True, gap="small"):
                if st.button("Update", icon=":material/edit:",
                             width="content"):
                    self._open_form(basket)
                st.button("Delete", icon=":material/delete:",
                          width="content", on_click=self._ask_delete,
                          args=(basket["basket_code"],))

        with st.container(key="bi-basket-panel"):
            # ✕ in the panel's top right corner goes back.
            st.button("Close", icon=":material/close:", key="records_close",
                      type="tertiary", help="Close this basket",
                      on_click=self._close)
            self._side_with_buttons("basket", panel, buttons)

    def _ask_delete(self, code):
        """Ask in the side panel before deleting (Delete's callback)."""
        st.session_state["records_deleting"] = {
            "version": st.session_state["table_version"], "code": code}

    def _deleting(self, code):
        """Return True if the side panel is asking to delete code."""
        asking = st.session_state.get("records_deleting")
        return (asking is not None
                and asking["version"] == st.session_state["table_version"]
                and asking["code"] == code)

    def _cancel_delete(self):
        """Stop asking (Cancel's callback)."""
        st.session_state["records_deleting"] = None

    def _delete_pop_up(self, basket):
        """Ask before deleting a basket, in a red box in the side panel;
        delete only if Confirm delete is pressed."""
        with st.container(key="bi-delete-ask", gap="small"):
            st.html("<p>This removes basket <b>" + self._name(
                basket["basket_code"]) + "</b> and its "
                + self._count(len(basket["items"]), "item")
                + ". It cannot be undone.</p>")
            with st.container(horizontal=True, gap="small"):
                confirm = st.button("Confirm delete", type="primary",
                                    key="records_confirm_delete")
                st.button("Cancel", key="records_cancel_delete",
                          on_click=self._cancel_delete)
        if confirm:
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
            start, count = self._page_controls(controls[0], "lines_rows",
                                               len(rows))
            shown = rows[start:start + count]
            with controls[1]:
                self._download_button(rows, "basket lines", True, "CSV")
            left, side = st.columns([836, 280], gap="small")
            with left:
                # One plain table, not split in two halves.
                st.html('<div class="bi-tablebox">'
                        + self._html_table(shown, False) + '</div>')
                self._pager("lines_rows", start, count, len(rows), "Lines")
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

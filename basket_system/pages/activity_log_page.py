"""The Activity log page: every line of the log, newest first.

Redesigned in build log entry 271 from the agreed mockup (build note
26). The log is listed as a timeline grouped by day. Filters choose the
kinds of entry shown, and two new ways narrow the list (decided on 9
December and declared in the report): a period switch (Last 7, 30 or 90
days, or All time) and a search box. A cream side panel says what is
logged; clicking an entry shows it there in full, a long SQL query laid
out to read.
"""

from datetime import date, timedelta

import streamlit as st

from basket_system.activity_logger import ActivityLogger, ActivityLoggerError
from basket_system.pages.page import Page


class ActivityLogPage(Page):
    """Shows the activity log and lets it be downloaded."""

    def __init__(self, activity_logger, report_exporter, settings):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._settings = settings

    TITLE = "Activity log"

    # The period switch: its choices and how many days each keeps (None
    # keeps everything).
    PERIODS = {"Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90,
               "All time": None}
    FIRST_PERIOD = "Last 30 days"

    # Words put on their own line when a query is laid out to read.
    QUERY_WORDS = ["FROM", "INNER JOIN", "LEFT JOIN", "WHERE", "GROUP BY",
                   "HAVING", "ORDER BY", "LIMIT"]

    def draw(self):
        """Show the log as a timeline, with the kinds, period and search
        that narrow it, and the side panel."""
        try:
            everything = self._activity_logger.entries()
        except ActivityLoggerError as error:
            st.title(self._page_title("Activity log"))
            st.error(self._plain(str(error)))
            return
        period = st.session_state.setdefault("log_period", self.FIRST_PERIOD)
        kinds = st.session_state.setdefault("log_kinds", [])
        search = st.session_state.get("log_search", "") or ""
        in_period = self._in_period(everything, period)
        shown = self._narrowed(in_period, kinds, search)

        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("Activity log"), width="content")
            with st.container(horizontal=True, horizontal_alignment="right",
                              vertical_alignment="center", gap="small"):
                self._filters(in_period)
                self._download(shown, kinds)
        st.html(self._context_line(in_period, shown, period, kinds, search))
        self._chips(kinds, search)
        # A line the log could not take earlier in this visit.
        if st.session_state["log_problem"] is not None:
            st.warning(self._plain(self._sentence(
                st.session_state["log_problem"])) + " Something done or "
                "tried in this visit has no line in the log below.")
        if len(everything) == 0:
            st.info("Nothing has been logged yet.")
            return

        filtered = len(kinds) > 0 or search.strip() != ""
        label = "Filtered log" if filtered else "Timeline"
        heading = "Everything logged"
        if self.PERIODS[period] is not None:
            heading = "The " + period.lower()
        with st.container(border=True, key="bi-box-log"):
            controls = self._box_head("log", label, heading, (1.4, 4))
            with controls[0]:
                st.text_input("Search", key="log_search",
                              placeholder="Search, e.g. a basket code or "
                              "file", label_visibility="collapsed",
                              icon=":material/search:", width=300)
                st.radio("Period", list(self.PERIODS), key="log_period",
                         horizontal=True, label_visibility="collapsed")
            timeline, side = self._chart_and_side()
            chosen = self._chosen(everything)
            with timeline:
                self._timeline(everything, shown, period, chosen)
            with side:
                if chosen is None:
                    st.html(self._summary(in_period, period))
                else:
                    self._entry_panel(chosen)

    # Narrowing the list

    def _in_period(self, entries, period):
        """Return the entries logged in the period chosen."""
        days = self.PERIODS[period]
        if days is None:
            return entries
        first = date.today() - timedelta(days=days - 1)
        return [entry for entry in entries if entry["when"].date() >= first]

    def _narrowed(self, entries, kinds, search):
        """Return the entries of the kinds chosen (all when none is) whose
        action or detail holds the search, in any capitals."""
        actions = []
        for kind in kinds:
            actions = actions + ActivityLogger.KINDS[kind]
        words = search.strip().lower()
        kept = []
        for entry in entries:
            if len(actions) > 0 and entry["action"] not in actions:
                continue
            if words != "" and words not in (
                    entry["action"] + " " + entry["detail"]).lower():
                continue
            kept.append(entry)
        return kept

    def _kind(self, action):
        """Return the kind an action belongs to, such as "SQL queries"."""
        for kind in ActivityLogger.KINDS:
            if action in ActivityLogger.KINDS[kind]:
                return kind
        return "Other"

    # The header, line and chips

    def _filters(self, entries):
        """Show the Filters button: one tick for each kind, with how many
        of the period's entries are of that kind."""
        chosen = st.session_state["log_kinds"]
        label = "Filters"
        if len(chosen) > 0:
            label = "Filters · " + str(len(chosen))
        with st.popover(label, icon=":material/filter_alt:"):
            with st.container(horizontal=True,
                              horizontal_alignment="distribute",
                              vertical_alignment="center",
                              key="bi-log-top"):
                st.caption("Show only")
                st.button("Clear filters", type="tertiary",
                          key="log_clear_kinds",
                          on_click=self._set_kinds, args=([],))
            for kind in ActivityLogger.KINDS:
                count = len([entry for entry in entries
                             if entry["action"] in ActivityLogger.KINDS[kind]])
                key = "log_tick_" + kind
                if key not in st.session_state:
                    st.session_state[key] = kind in chosen
                with st.container(horizontal=True,
                                  horizontal_alignment="distribute",
                                  vertical_alignment="center",
                                  key="bi-log-tick-"
                                  + kind.lower().replace(" ", "-")):
                    st.checkbox(kind, key=key, on_change=self._ticked,
                                args=(kind,))
                    st.caption(self._number(count))

    def _ticked(self, kind):
        """Show a kind or stop showing it only (a tick's callback)."""
        chosen = list(st.session_state["log_kinds"])
        if st.session_state["log_tick_" + kind]:
            if kind not in chosen:
                chosen.append(kind)
        elif kind in chosen:
            chosen.remove(kind)
        st.session_state["log_kinds"] = chosen

    def _set_kinds(self, kinds):
        """Show exactly these kinds, and set the ticks to match."""
        st.session_state["log_kinds"] = list(kinds)
        for kind in ActivityLogger.KINDS:
            st.session_state["log_tick_" + kind] = kind in kinds

    def _drop_kind(self, kind):
        """Stop showing only this kind (its chip's callback)."""
        self._set_kinds([name for name in st.session_state["log_kinds"]
                         if name != kind])

    def _clear_search(self):
        """Empty the search box (its chip's callback)."""
        st.session_state["log_search"] = ""

    def _clear_all(self):
        """Take every filter and the search away."""
        self._set_kinds([])
        self._clear_search()

    def _download(self, shown, kinds):
        """Show Download CSV: the entries shown, each with its exact time
        to the second, as stored."""
        download = []
        for entry in shown:
            download.append({
                "When": entry["when"].strftime(ActivityLogger.TIME_FORMAT),
                "Action": entry["action"],
                "Detail": entry["detail"],
            })
        name = "activity log"
        if len(kinds) == 1:
            name = name + " " + kinds[0]
        if len(download) == 0:
            download = {"When": [], "Action": [], "Detail": []}
        self._download_button(download, name, False, "Download CSV",
                              "primary")

    def _context_line(self, in_period, shown, period, kinds, search):
        """Return the line under the title, such as "18 entries in the last
        30 days: every change, download, query, load and reset, newest
        first.", or what the filters keep."""
        when = "in the log"
        if self.PERIODS[period] is not None:
            when = "in the " + period.lower()
        if len(kinds) == 0 and search.strip() == "":
            return ('<p class="bi-context"><b>'
                    + self._number(len(in_period)) + '</b> '
                    + self._entries(len(in_period), False) + ' ' + when
                    + ': every change, download, query, load and reset, '
                    'newest first.</p>')
        what = []
        if len(kinds) > 0:
            what.append(", ".join(kinds))
        if search.strip() != "":
            what.append('matching "' + self._name(search.strip()) + '"')
        return ('<p class="bi-context">Showing only <b>'
                + self._number(len(shown)) + '</b> of the '
                + self._entries(len(in_period)) + ' ' + when + ': '
                + "; ".join(what) + '.</p>')

    def _chips(self, kinds, search):
        """Show a chip for each kind chosen and for the search, each
        taking itself away, with Clear filters."""
        if len(kinds) == 0 and search.strip() == "":
            return
        with st.container(horizontal=True, gap="small",
                          key="bi-export-chips"):
            for kind in kinds:
                st.button(kind, icon=":material/close:",
                          key="log_chip_" + kind,
                          on_click=self._drop_kind, args=(kind,))
            if search.strip() != "":
                st.button("Matching “" + search.strip() + "”",
                          icon=":material/close:", key="log_chip_search",
                          on_click=self._clear_search)
            st.button("Clear filters", type="tertiary",
                      key="log_chips_clear", on_click=self._clear_all)

    def _entries(self, count, with_number=True):
        """Return "1 entry" or "18 entries" (or the word alone)."""
        word = "entry" if count == 1 else "entries"
        if with_number:
            return self._number(count) + " " + word
        return word

    # The timeline

    def _key(self, entry):
        """Return what tells an entry apart: its time, action and detail."""
        return (entry["when"].strftime(ActivityLogger.TIME_FORMAT),
                entry["action"], entry["detail"])

    def _chosen(self, entries):
        """Return the entry clicked, or None."""
        chosen = st.session_state.get("log_chosen")
        if chosen is None:
            return None
        for entry in entries:
            if self._key(entry) == chosen:
                return entry
        return None

    def _choose(self, key):
        """Choose the entry clicked, or go back if it was chosen already
        (each row's button's callback)."""
        if st.session_state.get("log_chosen") == key:
            key = None
        st.session_state["log_chosen"] = key

    def _close(self):
        """Go back to the summary (the ✕ button's callback)."""
        st.session_state["log_chosen"] = None

    def _show_all_time(self):
        """Show every entry (the empty period's link)."""
        st.session_state["log_period"] = "All time"

    def _day_name(self, day):
        """Return "Today", "Yesterday", or the day, such as "Sunday 6
        December"."""
        today = date.today()
        if day == today:
            return "Today"
        if day == today - timedelta(days=1):
            return "Yesterday"
        return day.strftime("%A ") + str(day.day) + day.strftime(" %B")

    def _timeline(self, everything, shown, period, chosen):
        """Show the entries grouped by day, newest first; each row can be
        clicked to see the entry in full."""
        if len(shown) == 0:
            if self.PERIODS[period] is not None and len(
                    self._narrowed(everything,
                                   st.session_state["log_kinds"],
                                   st.session_state.get("log_search", "")
                                   or "")) > 0:
                st.write("Nothing was logged in the " + period.lower()
                         + ".")
                st.button("Show all time", type="tertiary",
                          key="log_all_time", on_click=self._show_all_time)
            else:
                st.write("No entry matches.")
            return
        numbers = {}
        for number in range(len(everything)):
            numbers[self._key(everything[number])] = number
        chosen_key = None
        if chosen is not None:
            chosen_key = self._key(chosen)
        days = []
        for entry in shown:
            day = entry["when"].date()
            if len(days) == 0 or days[-1][0] != day:
                days.append((day, []))
            days[-1][1].append(entry)
        with st.container(gap=None, key="bi-log-table"):
            for day, entries in days:
                st.html('<div class="bi-log-day">' + self._day_name(day)
                        + ' <small>' + str(day.day) + day.strftime(" %B %Y")
                        + ' · ' + self._entries(len(entries))
                        + '</small></div>')
                for entry in entries:
                    key = self._key(entry)
                    mark = ""
                    if key == chosen_key:
                        mark = " on"
                    if entry["action"] == ActivityLogger.LOAD_FAILED:
                        mark = mark + " failed"
                    with st.container(key="bi-log-row-"
                                      + str(numbers[key])):
                        st.html('<div class="bi-log' + mark + '"><span>'
                                + entry["when"].strftime("%H:%M")
                                + '</span><b>' + self._name(entry["action"])
                                + '</b><span class="d">'
                                + self._detail(entry) + '</span></div>')
                        st.button("Open entry", key="log_open_"
                                  + str(numbers[key]), on_click=self._choose,
                                  args=(key,))

    def _detail(self, entry):
        """Return an entry's detail for its row: a query's row count
        first, then the query; codes and file names in a typewriter
        font, as the mockup shows them."""
        detail = self._name(entry["detail"])
        if entry["action"] == ActivityLogger.SQL_RUN:
            query, rows = self._query_and_rows(entry["detail"])
            if rows is not None:
                return (self._name(rows) + ' · <code>' + self._name(query)
                        + '</code>')
            return '<code>' + detail + '</code>'
        if entry["action"] == ActivityLogger.EXPORTED:
            return '<code>' + detail + '</code>'
        if self._kind(entry["action"]) == "Changes to baskets":
            words = detail.split(" ", 1)
            if len(words) == 2:
                return '<code>' + words[0] + '</code> ' + words[1]
        return detail

    def _query_and_rows(self, detail):
        """Split an SQL line's detail, "query (10 rows)", into the query
        and "10 rows"; the rows are None if it has no such ending."""
        if detail.endswith(")") and " (" in detail:
            query, rows = detail.rsplit(" (", 1)
            return query, rows[:-1]
        return detail, None

    # The side panel

    def _summary(self, entries, period):
        """Return the side panel: how many of each kind in the period,
        the newest entry and the failed loads."""
        rows = []
        for kind in ActivityLogger.KINDS:
            count = len([entry for entry in entries
                         if entry["action"] in ActivityLogger.KINDS[kind]])
            rows.append((kind, self._number(count)))
        rows.append(("", None))
        newest = "None"
        if len(entries) > 0:
            when = entries[0]["when"]
            newest = (self._day_name(when.date()) + ", "
                      + when.strftime("%H:%M"))
        failed = len([entry for entry in entries
                      if entry["action"] == ActivityLogger.LOAD_FAILED])
        rows = rows + [("Period", period), ("Newest entry", newest),
                       ("Failed loads", self._number(failed))]
        shown = '<div class="bi-side"><div class="bi-side-t">What is logged'
        shown = shown + '</div>'
        for label, value in rows:
            if value is None:
                shown = shown + '<hr>'
            else:
                shown = (shown + '<div class="bi-row" data-kind="' + label
                         + '"><span>' + label + '</span><b>' + value
                         + '</b></div>')
        return (shown + '<hr><p class="bi-hint">Click an entry to see it in '
                'full, including the exact time. Pick a period at the top '
                'right, use Filters for one kind of entry, or search for a '
                'basket code or file name.</p></div>')

    def _entry_panel(self, entry):
        """Show the entry clicked in full in the side panel: its action,
        exact time, kind, and the whole detail as stored (a query laid out
        on several lines to read)."""
        rows = [("When", self._shown_time(entry["when"])
                 + entry["when"].strftime(":%S")),
                ("Kind", self._kind(entry["action"]))]
        body = ""
        hint = "Click the entry again to go back."
        if entry["action"] == ActivityLogger.SQL_RUN:
            query, count = self._query_and_rows(entry["detail"])
            if count is not None:
                rows.append(("", None))
                rows.append(("Rows returned", count.split(" ")[-2]
                             if count.startswith("more than")
                             else count.split(" ")[0]))
            body = ('<div class="bi-sub">Query</div><pre class="bi-ai-pre '
                    'bi-query">' + self._name(self._laid_out(query))
                    + '</pre>')
            hint = ("The query is stored in full in the log file, on one "
                    "line; it is laid out here to read. " + hint)
        else:
            body = ('<div class="bi-sub">Detail</div><p class="bi-detail">'
                    + self._name(entry["detail"]) + '</p>')
        shown = ('<div class="bi-side"><div class="bi-side-t">'
                 + self._name(entry["action"]) + '</div>')
        for label, value in rows:
            if value is None:
                shown = shown + '<hr>'
            else:
                shown = (shown + '<div class="bi-row"><span>' + label
                         + '</span><b>' + self._name(value) + '</b></div>')
        shown = (shown + body + '<hr><p class="bi-hint">' + hint
                 + '</p></div>')
        with st.container(key="bi-log-entry"):
            st.button("Close", icon=":material/close:", key="log_close",
                      type="tertiary", help="Close this entry",
                      on_click=self._close)
            st.html(shown)

    def _laid_out(self, query):
        """Return a one-line query with each main word on a new line."""
        laid_out = query
        for word in self.QUERY_WORDS:
            laid_out = laid_out.replace(" " + word + " ", "\n" + word + " ")
        return laid_out

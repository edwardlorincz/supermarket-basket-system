"""What every part of the screen shares.

ScreenPart is the base of the pages and of the two parts the pages use
(FiltersBar and BasketForm). It holds the activity logger and report
exporter they all need, and the small helpers they share: numbers and
counts written for people, the Download CSV button, charts, and writing
to the activity log.
"""

import html

import streamlit as st

from basket_system.activity_logger import ActivityLogger, ActivityLoggerError
from basket_system.filter import Filter
from basket_system.report_exporter import CsvFormat
from basket_system.visualisation_service import VisualisationService


class ScreenPart:
    """Holds the services and helpers shared by every part of the
    screen."""

    def __init__(self, activity_logger, report_exporter):
        """Remember the activity log and the exporter every part uses."""
        self._activity_logger = activity_logger
        self._report_exporter = report_exporter

    SYSTEM_NAME = (
        "Supermarket Basket Data Management and AI-Ready Analytics System"
    )

    # The short name in the top bar and the browser tab.
    APP_NAME = "Basket Insights"

    # How dates are written inside the system, such as 2015-07-21.
    STORED_DATE = "%Y-%m-%d"

    # The most height a long table takes, in pixels; it scrolls after.
    TABLE_HEIGHT = 560

    # On the Statistics page, the table and the chart beside it.
    TABLE_AND_CHART = [1, 1.4]

    def _log(self, action, detail):
        """Write one line to the activity log.

        If the log cannot be written, the Overview and Activity log
        pages say so; the action itself has already happened and is not
        undone.
        """
        try:
            self._activity_logger.log(action, detail)
        except ActivityLoggerError as error:
            self._log_failed(error)

    def _log_failed(self, error):
        """Remember that a line could not be written to the activity
        log, so the Overview and Activity log pages say so.

        Kept apart from the dataset's problems, so it is not shown as
        one. The first failure is kept for the rest of the visit, even
        if later lines are written: the line it lost is still missing.
        Used by _log and by the basket changes, which the repository
        logs itself (Observer pattern).
        """
        if st.session_state["log_problem"] is None:
            st.session_state["log_problem"] = str(error)

    def _sentence(self, message):
        """Return message ending in a full stop, so another sentence can
        follow it. Most error messages are written without one."""
        if message.endswith("."):
            return message
        return message + "."

    def _stored_date(self, chosen_date):
        """Return a date from a date picker as YYYY-MM-DD text, or None."""
        if chosen_date is None:
            return None
        return chosen_date.strftime(self.STORED_DATE)

    def _shown_time(self, when):
        """Return a date and time in words, such as "1 December 2026,
        22:21", as the Dataset and Activity log pages show it."""
        # The day of the month without a leading 0, such as "1", not "01".
        return str(when.day) + when.strftime(" %B %Y, %H:%M")

    def _basket_was_changed(self, notice):
        """Go back to the Records page and say what was done."""
        st.session_state["notice"] = notice
        # A new table, so the old row is no longer selected.
        st.session_state["table_version"] += 1
        st.rerun()

    def _download_button(self, table, name, filtered, label="Download CSV",
                         kind="secondary"):
        """Show a Download CSV button that saves table, as on screen.

        name says what the table is; when filtered is True, the filters
        applied are added to the file's name, such as
        "most-purchased-member-2552.csv". label is the button's text; the
        most pages use the short "CSV". Each
        download is logged. kind "primary" makes it the green main button,
        as in a page's title row.
        """
        file_name = self._file_name(name, filtered) + "." + CsvFormat.extension
        content = self._report_exporter.export({name: table}, CsvFormat())
        if st.download_button(
            label, content, file_name=file_name,
            mime=CsvFormat.mime_type, icon=":material/download:",
            key="download_" + file_name, type=kind,
        ):
            self._log(ActivityLogger.EXPORTED, file_name)

    def _file_name(self, name, filtered):
        """Return name, and the filters if filtered, as a file name made
        of small letters, digits and dashes only."""
        words = name
        if filtered and not st.session_state["filter"].is_empty():
            words = words + " " + st.session_state["filter"].describe()
        letters = ""
        for character in words.lower():
            if character.isalnum():
                letters = letters + character
            else:
                letters = letters + " "
        return "-".join(letters.split())

    def _page_link(self, title, label):
        """Show a link that opens the page called title in the top bar.
        The top bar's pages are kept by UserInterface.run; a page drawn
        on its own (as the tests do) has no top bar, so the label is
        shown as plain text instead."""
        pages = st.session_state.get("top_bar_pages")
        if pages is None:
            st.caption(label)
            return
        st.page_link(pages[title], label=label + " →")

    def _show_chart(self, chart):
        """Show a chart across the width of its column."""
        st.altair_chart(chart, use_container_width=True)

    def _table_height(self, rows):
        """Return the height in pixels for a table of rows lines: just
        tall enough for them, up to TABLE_HEIGHT, after which the table
        scrolls. So a short table leaves no empty box below its lines.
        """
        # Streamlit draws each line, and the heading, 35 pixels tall.
        height = (rows + 1) * 35 + 3
        if height > self.TABLE_HEIGHT:
            return self.TABLE_HEIGHT
        return height

    @staticmethod
    def _plain(text):
        """Return text with a backslash before each mark Streamlit would
        read as formatting, so a name such as my*file.csv is shown as it
        is written. $ (a formula) is such a mark, and so are . ) + -
        and &, which make a list or a symbol at the start of a line. A
        backslash does not stop an emoji code such as :smile: or a link
        made from an e-mail address or a www name, so a zero-width space
        (which is not seen) goes after each colon and @, and a word
        joiner (also not seen) before each full stop. A word joiner,
        unlike a zero-width space, never lets a line break there, so a
        full stop is not left alone on a new line. A name copied from
        the page and typed back in has both removed again: by
        DataCleaner.tidy_item_name in the basket form, and by SqlPage in
        a query. Used wherever a typed value, a file
        name or a message holding one is shown.

        A static method (the OOP lab), as it needs nothing from the
        object, so the start-up error, shown before any page is made,
        can use it too."""
        shown = ""
        for character in text:
            if character == ".":
                shown = shown + "\u2060"
            if character in "\\*_`#[]<>~|$.)+-&":
                shown = shown + "\\"
            shown = shown + character
            if character == ":" or character == "@":
                shown = shown + "\u200b"
        return shown

    def _count(self, count, word):
        """Return count and word, such as "1 basket" or "8 baskets"."""
        if count == 1:
            return "1 " + word
        return self._number(count) + " " + word + "s"

    def _number(self, value):
        """Return a whole number as text with commas, such as 38,765."""
        return format(value, ",")

    # The pages' sections:
    # a white box with a grey label, a title and a row of pill controls
    # on the right; a chart beside a cream side panel; bars that can be
    # clicked to describe them in the panel.

    def _box_head(self, anchor, label, title, widths=(3, 2)):
        """Draw a section's grey label and title (with the name a link
        can jump to) and return its controls row twice, for code that
        adds two controls: one row of pills at the right end, drawn in
        the order they are added. widths shares the line between the
        title and the controls; a section with many controls gives them
        more room so they stay on one line."""
        head, right = st.columns(list(widths), vertical_alignment="top")
        head.html('<div class="bi-sec-head" id="bi-' + anchor + '">'
                  '<div class="bi-k">' + label + '</div><h2>'
                  + self._name(title) + '</h2></div>')
        controls = right.container(horizontal=True,
                                   horizontal_alignment="right",
                                   vertical_alignment="center",
                                   key="bi-controls-" + anchor)
        return [controls, controls]

    def _chart_and_side(self):
        """Return the chart's column and the side panel's column. The
        panel is wide enough for a button such as "Filter by
        preservation products" on one line."""
        # The proportions: the chart 830 pixels, the panel 280.
        return st.columns([830, 280], gap="small")

    def _chosen(self, chart, labels, store="overview"):
        """Return the label of the bar chosen on chart, or None.

        A click on the chart is applied here, before the chart is drawn,
        so a click redraws the page once: Streamlit keeps the chart's
        last click under its key. Clicking the chosen bar again goes back
        to none. The chart then gets a new key, so the same click is not
        applied twice. A choice no longer on the chart (fewer rows shown,
        or other baskets) is forgotten. store names the page's own place
        in the session, such as "overview" or "statistics"."""
        versions = st.session_state[store + "_versions"]
        chosen_now = st.session_state[store + "_chosen"]
        key = store + "_" + chart + "_" + str(versions.get(chart, 0))
        if key in st.session_state:
            clicked = st.session_state[key]["selection"].get(
                VisualisationService.CLICK, [])
            if len(clicked) > 0:
                label = str(clicked[0]["Label"])
                if chosen_now.get(chart) == label:
                    chosen_now[chart] = None
                else:
                    chosen_now[chart] = label
                versions[chart] = versions.get(chart, 0) + 1
        chosen = chosen_now.get(chart)
        if chosen not in labels:
            chosen_now[chart] = None
            return None
        return chosen

    def _clickable(self, chart, name, store="overview"):
        """Show a chart whose bars can be clicked; the click is applied
        by _chosen on the next run."""
        versions = st.session_state[store + "_versions"]
        key = store + "_" + name + "_" + str(versions.get(name, 0))
        st.altair_chart(chart, use_container_width=True, on_select="rerun",
                        key=key)

    def _panel(self, heading, big, after, rows, notes, hint, plain=False):
        """Return a cream side panel: a heading, one big number and what
        it means, label and value rows, notes and a small grey hint.
        plain gives the heading as plain grey words, as on the
        Overview, not as a bold title; an empty hint leaves the
        hint out."""
        title = '<div class="bi-side-t">' + heading + '</div>'
        if plain:
            title = '<div class="bi-side-h">' + heading + '</div>'
        shown = ('<div class="bi-side">' + title + '<span class="bi-n">'
                 + big + '</span>' + after)
        if len(rows) > 0:
            shown = shown + '<hr>'
            for label, value in rows:
                # A row with no value starts a group, such as "Most often
                # bought with"; an empty one draws a line.
                if value is None and label == "":
                    shown = shown + '<hr>'
                elif value is None:
                    shown = shown + '<div class="bi-sub">' + label + '</div>'
                else:
                    shown = (shown + '<div class="bi-row"><span>' + label
                             + '</span><b>' + value + '</b></div>')
        for note in notes:
            shown = shown + '<hr><p>' + note + '</p>'
        if hint == "":
            return shown + '</div>'
        return shown + '<hr><p class="bi-hint">' + hint + '</p></div>'

    # Charts drawn as HTML bars,
    # each with a button that cannot be seen over it, so a click
    # anywhere on a bar chooses it, as on the Records rows. A Streamlit
    # chart that can be clicked cannot also show text such as a count at
    # the end of a bar or above a column.

    def _pick(self, store, chart, label):
        """Choose a bar, or go back if it was chosen already (each bar's
        button's callback)."""
        chosen = st.session_state[store + "_chosen"]
        if chosen.get(chart) == label:
            chosen[chart] = None
        else:
            chosen[chart] = label

    def _picked(self, store, chart, labels):
        """Return the bar chosen on an HTML chart, or None. A choice no
        longer on the chart (fewer rows shown, other baskets) is
        forgotten."""
        chosen = st.session_state[store + "_chosen"]
        if chosen.get(chart) not in labels:
            chosen[chart] = None
        return chosen.get(chart)

    def _ranking_bars(self, store, chart, rows, chosen, label_width=None,
                      notes=None):
        """Draw rows as a ranking: the name on the left,
        the bar, and the count just after it. rows is a list of (name,
        count); the longest bar is the largest count. label_width, in
        pixels, widens the names' column (for pairs of items). notes, if
        given, maps a name to a short text shown in grey after its count
        (such as its return rate); the bars are then shortened to leave
        room for it."""
        width = ""
        if label_width is not None:
            width = (' style="grid-template-columns:' + str(label_width)
                     + 'px 1fr"')
        largest = max([count for name, count in rows] + [1])
        longest = 87.7 if notes is None else 78
        with st.container(gap=None, key="bi-rank-" + chart):
            for number in range(len(rows)):
                name, count = rows[number]
                mark = ""
                if chosen is not None:
                    mark = " on" if name == chosen else " off"
                note = ""
                if notes is not None and name in notes:
                    note = '<em>' + self._name(notes[name]) + '</em>'
                with st.container(key="bi-rank-row-" + chart + "-"
                                  + str(number)):
                    st.html('<div class="bi-hb' + mark + '"' + width
                            + '><span class="l">'
                            + self._name(name) + '</span><span class="t">'
                            '<i style="width:' + str(round(
                                count * longest / largest, 2)) + '%"></i><b>'
                            + self._number(count) + '</b>' + note
                            + '</span></div>')
                    st.button("Choose " + name, key=store + "_" + chart
                              + "_bar_" + str(number), on_click=self._pick,
                              args=(store, chart, name))

    def _column_bars(self, store, chart, columns, chosen, height,
                     with_values=False, colours=None):
        """Draw columns: rounded bars on faint lines, a name
        under each, and (with_values) its value above it. columns is a
        list of (label, value, name under it, text above it); height is
        the bars' area in pixels; colours, if given, is each column's
        colour (such as the months of the second year in amber)."""
        largest = max([value for label, value, under, above in columns]
                      + [1])
        top = 26 if with_values else 0
        with st.container(horizontal=True, gap=None,
                          key="bi-cols-" + chart):
            for number in range(len(columns)):
                label, value, under, above = columns[number]
                mark = ""
                if chosen is not None:
                    mark = " on" if label == chosen else " off"
                bar = max(round(value * (height - top) / largest), 4)
                shown = ('<div class="bi-cb' + mark + '" style="height:'
                         + str(height + 24) + 'px"><div class="a" style="'
                         'height:' + str(height) + 'px">')
                if with_values:
                    shown = shown + '<b>' + self._name(above) + '</b>'
                colour = ""
                if colours is not None:
                    colour = ";background:" + colours[number]
                shown = (shown + '<i style="height:' + str(bar) + 'px'
                         + colour + '"></i>'
                         '</div><span>' + self._name(under) + '</span></div>')
                with st.container(key="bi-col-" + chart + "-" + str(number)):
                    st.html(shown)
                    st.button("Choose " + str(label), key=store + "_" + chart
                              + "_bar_" + str(number), on_click=self._pick,
                              args=(store, chart, label))

    def _side_with_buttons(self, key, panel, buttons):
        """Show a side panel with buttons inside it: the
        panel's text, then the buttons drawn by buttons (a function),
        then the panel's grey hint last. A panel drawn as HTML cannot
        hold buttons, so the cream box is a Streamlit container, found by
        its key ("bi-sidebox-..."), with the text above and below the
        buttons."""
        body, hint = panel.split('<hr><p class="bi-hint">')
        with st.container(key="bi-sidebox-" + key, gap="small"):
            st.html(body + '</div>')
            buttons()
            st.html('<div class="bi-side"><hr><p class="bi-hint">' + hint)

    def _name(self, text):
        """Return an item name or other text made safe to put in HTML,
        so a name such as "<b>" is shown as written."""
        return html.escape(text)

    def _capital(self, text):
        """Return text with a capital first letter."""
        return text[:1].upper() + text[1:]

    def _word(self, count, word, with_number=False):
        """Return word for count, "basket" or "baskets", with the number
        first when with_number is True."""
        if count != 1:
            word = word + "s"
        if with_number:
            return self._number(count) + " " + word
        return word

    def _size(self, size):
        """Return a basket size as words: "1 item" or "2 items"."""
        if size == 1:
            return "1 item"
        return str(size) + " items"

    def _percent(self, part, whole, places=1):
        """Return part as a percentage of whole, such as "65.4%"."""
        if places == 0:
            return str(round(part * 100 / whole)) + "%"
        return str(round(part * 100 / whole, places)) + "%"

    # A table longer than this is split into two halves side by side, so
    # a section stays short.
    HALF = 12

    def _rows_control(self, key, available, starting):
        """Show Rows to show (typed, or stepped with − and +) with an
        "All n" button, and return the number chosen. It goes up to every
        row there is.
        starting is how many it shows at first (settings.ini)."""
        start = min(starting, available)
        if key in st.session_state and st.session_state[key] > available:
            # Fewer rows than before, after a filter: the box would refuse
            # its own number.
            st.session_state[key] = available
        # One cream pill: Rows to show − n + and All n.
        with st.container(horizontal=True, vertical_alignment="center",
                          key="bi-rows-" + key, gap="small"):
            rows = st.number_input("Rows to show", min_value=1,
                                   max_value=available, value=start, step=1,
                                   key=key, width=200)
            st.button("All " + self._number(available), key=key + "_all",
                      on_click=self._set_rows, args=(key, available),
                      type="tertiary")
        return rows

    def _set_rows(self, key, rows):
        """Set a Rows to show box (the "All n" button's callback)."""
        st.session_state[key] = rows

    # Columns whose numbers are names, not amounts: shown without commas.
    NAME_COLUMNS = ["Member", "Different items"]

    def _table(self, table, commas=True):
        """Show a table under its chart: a plain
        table on the white section, grey headings over a line, numbers
        on the right with commas, every line and no inner scrolling. A
        long one is split into two halves side by side. The CSV button
        above it saves the same rows."""
        if len(table) == 0:
            return
        if len(table) <= self.HALF:
            st.html('<div class="bi-tablebox">'
                    + self._html_table(table, commas)
                    + '</div>')
            return
        middle = (len(table) + 1) // 2
        st.html('<div class="bi-tablebox"><div class="bi-halves">'
                + self._html_table(table[:middle], commas)
                + self._html_table(table[middle:], commas) + '</div></div>')

    def _html_table(self, rows, commas=True):
        """Return rows as an HTML table, every value escaped."""
        headings = list(rows[0])
        right = []
        for heading in headings:
            value = rows[0][heading]
            right.append(isinstance(value, (int, float))
                         or (isinstance(value, str) and value.endswith("%")))
        shown = '<table class="bi-table"><tr>'
        for number in range(len(headings)):
            shown = (shown + '<th' + (' class="n"' if right[number] else '')
                     + '>' + self._name(headings[number]) + '</th>')
        shown = shown + '</tr>'
        for row in rows:
            shown = shown + '<tr>'
            for number in range(len(headings)):
                text = self._cell(headings[number], row[headings[number]],
                                  commas)
                shown = (shown + '<td' + (' class="n"' if right[number]
                                          else '') + '>' + text + '</td>')
            shown = shown + '</tr>'
        return shown + '</table>'

    def _cell(self, heading, value, commas=True):
        """Return one table cell's text, escaped: numbers with commas
        (not in a name column such as Member). A page can give a column
        its own look by overriding this (Item links marks each lift)."""
        if value is None:
            return ""
        if (commas and isinstance(value, int)
                and heading not in self.NAME_COLUMNS):
            return self._number(value)
        return self._name(str(value))

    def _intro_panel(self, heading, intro, rows, small, hint):
        """Return a cream side panel that opens with a bold heading and a
        sentence saying what it counts, then label and value rows, a
        small grey line under them (small, may be empty) and the hint
        (may be empty), for the Item links page."""
        shown = ('<div class="bi-side"><div class="bi-side-t">' + heading
                 + '</div><p class="bi-intro">' + intro + '</p><hr>')
        for label, value in rows:
            shown = (shown + '<div class="bi-row"><span>' + label
                     + '</span><b>' + value + '</b></div>')
        if small != "":
            shown = shown + '<p class="bi-hint bi-small">' + small + '</p>'
        if hint == "":
            return shown + '</div>'
        return shown + '<hr><p class="bi-hint">' + hint + '</p></div>'

    def _row_table(self, key, columns, rows, on_click):
        """Draw a table whose every row can be clicked, for the
        tables on an item's links: each row is drawn in HTML with a
        button that cannot be seen over it (as the Records rows).
        columns is a list of (heading, width, numbers on the right);
        rows is a list of (cells as HTML, what on_click is given)."""
        template = " ".join(width for heading, width, right in columns)
        style = ' style="grid-template-columns:' + template + '"'

        def line(cells, extra=""):
            """Return one row of the table as HTML, its cells side by side."""
            shown = ""
            for number in range(len(columns)):
                place = ' class="n"' if columns[number][2] else ""
                shown = (shown + '<span' + place + '>' + cells[number]
                         + '</span>')
            return ('<div class="bi-gr' + extra + '"' + style + '>' + shown
                    + '</div>')

        with st.container(gap=None, key="bi-grt-" + key):
            st.html(line([self._name(heading) for heading, width, right
                          in columns], " bi-gr-head"))
            for number in range(len(rows)):
                cells, argument = rows[number]
                with st.container(key="bi-gr-row-" + key + "-"
                                  + str(number)):
                    st.html(line(cells))
                    st.button("Move to " + str(argument),
                              key=key + "_go_" + str(number),
                              on_click=on_click, args=(argument,))

    def _search_labels(self, counts):
        """Return the search list's label for each item, such as
        "whole milk · 2,363 baskets", padded with spaces at the end so
        that, among equally close matches, the most bought comes first.

        counts holds each item's baskets, most bought first. Streamlit
        orders the matches by a closeness score in which every character
        of a label costs 0.005, so short names won: "milk" listed
        uht-milk before whole milk. Every label is first padded to the
        same length; then the first 10 items get 0 to 9 extra spaces in
        order, and the rest share 10 to 19 in groups, so a less bought
        item scores a little lower. 19 spaces cost 0.095, less than the
        0.1 that separates one kind of match from a better one (such as
        a match at the start of a word against one inside it), so a
        closer match still comes first. The spaces are not seen.
        """
        labels = {}
        for name in counts:
            labels[name] = (name + " · "
                            + self._count(counts[name], "basket"))
        longest = 0
        for name in labels:
            longest = max(longest, len(labels[name]))
        rank = 0
        rest = max(len(labels) - 10, 1)
        for name in labels:
            if rank < 10:
                extra = rank
            else:
                extra = 10 + (rank - 10) * 10 // rest
            labels[name] = labels[name].ljust(longest + min(extra, 19))
            rank = rank + 1
        return labels

    # The filters in words, shared by the Statistics and Records pages.

    def _with(self, basket_filter, **changes):
        """Return a copy of basket_filter with some choices changed."""
        choices = {
            "member_number": basket_filter.member_number,
            "item": basket_filter.item,
            "date_from": basket_filter.date_from,
            "date_to": basket_filter.date_to,
            "month": basket_filter.month,
            "year": basket_filter.year,
            "smallest_basket": basket_filter.smallest_basket,
            "largest_basket": basket_filter.largest_basket,
        }
        for name in changes:
            choices[name] = changes[name]
        return Filter(**choices)

    def _what(self, basket_filter):
        """Return the filters in words, as the context line and titles
        use them, such as "that contain whole milk, from May 2014"."""
        parts = []
        if basket_filter.item is not None:
            parts.append("that contain " + basket_filter.item)
        if basket_filter.member_number is not None:
            parts.append("of member " + str(basket_filter.member_number))
        month = basket_filter.month
        year = basket_filter.year
        if month is not None and year is not None:
            parts.append("from " + Filter.MONTHS[month - 1] + " "
                         + str(year))
        elif month is not None:
            parts.append("from " + Filter.MONTHS[month - 1])
        elif year is not None:
            parts.append("from " + str(year))
        if basket_filter.date_from is not None:
            parts.append("from " + basket_filter.date_from)
        if basket_filter.date_to is not None:
            parts.append("up to " + basket_filter.date_to)
        smallest = basket_filter.smallest_basket
        largest = basket_filter.largest_basket
        if smallest is not None and smallest == largest:
            parts.append("with " + self._size(smallest))
        elif smallest is not None and largest is not None:
            parts.append("with " + str(smallest) + " to " + str(largest)
                         + " items")
        elif smallest is not None:
            parts.append("with " + str(smallest) + " or more items")
        elif largest is not None:
            parts.append("with " + str(largest) + " or fewer items")
        return ", ".join(parts)

    def _when(self, text):
        """Return a month or date in words, such as "May 2014" or
        "10 January 2015"."""
        if len(text) == 7:
            return Filter.MONTHS[int(text[5:7]) - 1] + " " + text[:4]
        # The day of the month without a leading 0, such as "1", not "01".
        return (str(int(text[8:10])) + " "
                + Filter.MONTHS[int(text[5:7]) - 1] + " " + text[:4])

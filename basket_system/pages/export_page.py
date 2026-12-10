"""The Export page: the full report as one Excel file, the sections
chosen, or one section as a CSV file, and the baskets in the two shapes
AI tools read.

Redesigned in build log entry 270 from the agreed mockup (build note
25). The green Download Excel button sits in the title row. Filters
choose which of the report's sections go in the file (a new feature,
declared in the report): each section left out shows as a chip under
the title. The report panel previews the chosen sections, the first
rows of each, with a side panel listing what is in the file; with only
one section chosen it also offers that section as CSV. The two files
for AI tools are cards with a preview of their first lines.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLogger
from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page
from basket_system.report_exporter import CsvFormat, ExcelFormat


class ExportPage(Page):
    """Offers the full report, its chosen sections and the AI files as
    downloads."""

    def __init__(self, activity_logger, report_exporter):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)

    TITLE = "Export"

    # The name of the full report's file.
    REPORT_FILE = "basket-report"

    # The report's sections in groups, as the Filters list shows them.
    GROUPS = [
        ("Summary", ["Totals", "Key findings"]),
        ("Items", ["Items", "Repeat purchases"]),
        ("Members", ["Most active members", "Baskets per member"]),
        ("Baskets", ["Basket sizes", "Baskets per month", "Years compared"]),
        ("Links", ["Item associations", "Most connected items"]),
    ]

    # How many rows of a section the preview shows, as the mockup: every
    # row of a short section, the first 8 of a long one, the first 6 of a
    # wide one.
    PREVIEW_ALL = 12
    PREVIEW_FIRST = 8
    PREVIEW_WIDE = 6

    # Sections whose tables take the preview's full width, as the mockup.
    WIDE = ["Items", "Item associations", "Years compared"]

    # The two files for AI tools: (title, file name, tag, what it suits).
    AI_FILES = [
        ("Baskets as lists", "baskets-for-ai-list",
         "Association rule mining",
         "One row per basket, its items joined by a semicolon: the shape "
         "association rule mining reads, such as the Apriori algorithm."),
        ("Baskets as a table", "baskets-for-ai-table", "Machine learning",
         "One row per basket and one column per item, 1 if the basket "
         "holds it and 0 if not: the shape machine-learning libraries "
         "read."),
    ]

    def draw(self):
        """Offer the report's chosen sections as Excel (or one as CSV),
        and every basket in the two shapes AI tools read."""
        try:
            sections = self._report_exporter.report_sections()
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.title(self._page_title("Export"))
            st.error(self._plain(str(error)))
            return
        left_out = st.session_state.setdefault("export_left_out", [])
        chosen = {}
        for name in sections:
            if name not in left_out:
                chosen[name] = sections[name]

        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("Export"), width="content")
            with st.container(horizontal=True, horizontal_alignment="right",
                              vertical_alignment="center", gap="small"):
                self._filters(sections)
                self._excel_button(chosen, "Download Excel · "
                                   + self._count(len(chosen), "sheet"),
                                   "export_excel")
        st.caption("Every basket: the filters on Records, Statistics and "
                   "Item links do not apply here. Filters on this page "
                   "choose which sections go in the file.")
        self._chips(sections)
        self._report_panel(sections, chosen)
        self._data_for_ai_tools()

    # The section filter (a new feature, build log entry 270)

    def _filters(self, sections):
        """Show the Filters button: a list of the sections, in groups,
        each ticked while it is in the file."""
        with st.popover("Filters", icon=":material/filter_alt:"):
            with st.container(horizontal=True,
                              horizontal_alignment="distribute",
                              vertical_alignment="center",
                              key="bi-export-top"):
                st.caption("Untick anything you don't want in the file")
                st.button("Clear filters", type="tertiary",
                          key="export_clear", on_click=self._set_left_out,
                          args=([],))
            for group, names in self.GROUPS:
                with st.container(horizontal=True,
                                  horizontal_alignment="distribute",
                                  vertical_alignment="center",
                                  key="bi-export-group-" + group.lower()):
                    st.html('<div class="bi-k">' + group + '</div>')
                    st.button("Remove group", type="tertiary",
                              key="export_remove_" + group.lower(),
                              on_click=self._remove_group, args=(names,))
                for name in names:
                    if name not in sections:
                        continue
                    with st.container(horizontal=True,
                                      horizontal_alignment="distribute",
                                      vertical_alignment="center",
                                      key="bi-export-tick-"
                                      + str(list(sections).index(name))):
                        key = "export_tick_" + name
                        if key not in st.session_state:
                            st.session_state[key] = (
                                name not in
                                st.session_state["export_left_out"])
                        st.checkbox(name, key=key, on_change=self._ticked,
                                    args=(name,))
                        st.caption(self._count(len(sections[name]), "row"))

    def _ticked(self, name):
        """Put a section in the file or leave it out (a tick's
        callback)."""
        left_out = list(st.session_state["export_left_out"])
        if st.session_state["export_tick_" + name]:
            if name in left_out:
                left_out.remove(name)
        elif name not in left_out:
            left_out.append(name)
        st.session_state["export_left_out"] = left_out

    def _remove_group(self, names):
        """Leave a whole group out (Remove group's callback)."""
        left_out = list(st.session_state["export_left_out"])
        for name in names:
            if name not in left_out:
                left_out.append(name)
        self._set_left_out(left_out)

    def _set_left_out(self, left_out):
        """Leave out exactly these sections, and set the ticks to match."""
        st.session_state["export_left_out"] = list(left_out)
        for group, names in self.GROUPS:
            for name in names:
                st.session_state["export_tick_" + name] = (
                    name not in left_out)

    def _put_back(self, name):
        """Put one section back in the file (its chip's callback)."""
        left_out = list(st.session_state["export_left_out"])
        if name in left_out:
            left_out.remove(name)
        self._set_left_out(left_out)

    def _chips(self, sections):
        """Show "Without Items ✕" for each section left out, and Clear
        filters when there is one or more."""
        left_out = [name for name in sections
                    if name in st.session_state["export_left_out"]]
        if len(left_out) == 0:
            return
        with st.container(horizontal=True, gap="small",
                          key="bi-export-chips"):
            for name in left_out:
                st.button("Without " + name, icon=":material/close:",
                          key="export_chip_" + name,
                          help="Put this section back in the file",
                          on_click=self._put_back, args=(name,))
            st.button("Clear filters", type="tertiary",
                      key="export_chips_clear",
                      on_click=self._set_left_out, args=([],))

    # The report panel

    def _excel_button(self, chosen, label, key):
        """Show the Download Excel button for the chosen sections."""
        file_name = self.REPORT_FILE + "." + ExcelFormat.extension
        if len(chosen) == 0:
            st.button(label, icon=":material/download:", type="primary",
                      disabled=True, key=key,
                      help="Every section is left out: tick one in Filters")
            return
        if st.download_button(
            label, self._report_exporter.export(chosen, ExcelFormat()),
            file_name=file_name, mime=ExcelFormat.mime_type,
            icon=":material/download:", type="primary", key=key,
        ):
            self._log(ActivityLogger.EXPORTED, file_name)

    def _report_panel(self, sections, chosen):
        """Show the preview of the chosen sections and what is in the
        file."""
        missing = len(sections) - len(chosen)
        heading = "Full report"
        about = "Every section of the report in one Excel file, a sheet each."
        if missing > 0:
            heading = ("Full report without "
                       + self._count(missing, "section"))
            about = ("The report with the sections in the chips above left "
                     "out, a sheet each.")
        with st.container(border=True, key="bi-box-export"):
            self._box_head("export", "Excel report", heading)
            st.html('<p class="bi-note">' + about + '</p>')
            if len(chosen) == 0:
                st.info("Every section is left out. Tick one in Filters, or "
                        "press Clear filters, to make a file.")
                return
            preview, side = self._chart_and_side()
            preview.html(self._preview(sections, chosen))
            with side:
                self._in_the_file(sections, chosen)

    def _preview(self, sections, chosen):
        """Return the preview: the chosen sections, the first rows of
        each, in two columns as the mockup draws them."""
        numbers = list(sections)
        title = "Basket report"
        if len(chosen) < len(sections):
            title = "Basket report (filtered)"
        shown = ('<div class="bi-sheet"><div class="bi-sheet-h"><h3>' + title
                 + '</h3><span>' + str(len(chosen)) + ' of '
                 + self._count(len(sections), "section")
                 + ' · every basket</span></div><div class="bi-sheet-flow">')
        for name in chosen:
            rows = chosen[name]
            first = rows
            if name in self.WIDE:
                first = rows[:self.PREVIEW_WIDE]
            elif len(rows) > self.PREVIEW_ALL:
                first = rows[:self.PREVIEW_FIRST]
            wide = ""
            if name in self.WIDE:
                wide = " wide"
            shown = (shown + '<div class="bi-sheet-s' + wide + '" id="bi-sec-'
                     + str(numbers.index(name) + 1) + '"><div class="bi-sheet-'
                     't"><i>' + "%02d" % (numbers.index(name) + 1) + '</i>'
                     + self._name(name) + '<span>'
                     + self._count(len(rows), "row") + '</span></div>'
                     + self._sheet_table(first))
            if len(rows) > len(first):
                shown = (shown + '<p class="bi-more">+ '
                         + self._number(len(rows) - len(first))
                         + ' more rows in the file</p>')
            shown = shown + '</div>'
        return shown + '</div></div>'

    def _sheet_table(self, rows):
        """Return rows as a small table: numbers on the right, with
        commas (not member numbers), shares with a % sign."""
        if len(rows) == 0:
            return '<p class="bi-more">No rows.</p>'
        names = list(rows[0])
        shown = '<table class="bi-table"><tr>'
        for name in names:
            mark = ""
            if isinstance(rows[0][name], (int, float)):
                mark = ' class="n"'
            shown = shown + '<th' + mark + '>' + self._name(name) + '</th>'
        shown = shown + '</tr>'
        for row in rows:
            shown = shown + '<tr>'
            for name in names:
                value = row[name]
                if isinstance(value, bool):
                    # Shown as the Excel file's reader would say it.
                    value = "Yes" if value else "No"
                if not isinstance(value, (int, float)):
                    shown = (shown + '<td>' + self._name(str(value))
                             + '</td>')
                    continue
                if name in self.NAME_COLUMNS:
                    text = str(value)
                elif isinstance(value, float):
                    text = str(value)
                    if "%" in name:
                        text = text + "%"
                else:
                    text = self._number(value)
                shown = shown + '<td class="n">' + text + '</td>'
            shown = shown + '</tr>'
        return shown + '</table>'

    def _in_the_file(self, sections, chosen):
        """Show the side panel: sheets, rows and the file name, and the
        sections chosen with their row counts (each a link to its part
        of the preview). With one section chosen it offers that section
        as a CSV file too."""
        numbers = list(sections)
        rows = 0
        for name in chosen:
            rows = rows + len(chosen[name])
        listed = '<ol class="bi-file-list">'
        for name in chosen:
            number = numbers.index(name) + 1
            listed = (listed + '<li><a href="#bi-sec-' + str(number)
                      + '"><i>' + "%02d" % number + '</i>'
                      + self._name(name) + '<b>'
                      + self._number(len(chosen[name])) + '</b></a></li>')
        listed = listed + '</ol>'
        panel = ('<div class="bi-side"><div class="bi-side-t">In the file'
                 '</div><div class="bi-row"><span>Sheets</span><b>'
                 + str(len(chosen)) + ' of ' + str(len(sections))
                 + '</b></div><div class="bi-row"><span>Rows</span><b>'
                 + self._number(rows) + '</b></div><div class="bi-row"><span>'
                 'File</span><b>' + self.REPORT_FILE + '.'
                 + ExcelFormat.extension + '</b></div><hr>' + listed
                 + '<hr><p class="bi-hint">Click a section to jump to it. The '
                 'preview shows the first rows; the file holds every row.'
                 '</p></div>')
        if len(chosen) != 1:
            st.html(panel)
            return
        name = list(chosen)[0]

        def buttons():
            """The buttons under the preview when one section is chosen."""
            st.html('<p class="bi-hint">Only one section: it can also be '
                    'saved as a CSV file.</p>')
            self._download_button(chosen[name], name, False,
                                  "Download it as CSV")

        self._side_with_buttons("export", panel, buttons)

    # The files for AI tools

    def _data_for_ai_tools(self):
        """Offer every basket in the two shapes AI tools read, each as a
        card with a preview of its first lines."""
        try:
            tables = [self._report_exporter.basket_list(),
                      self._report_exporter.basket_table()]
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        with st.container(border=True, key="bi-box-ai"):
            self._box_head("ai", "For AI tools",
                           "Every basket, ready for AI tools")
            st.html('<p class="bi-note">Two CSV files shaped for the tools '
                    "the report suggests for future work. Filters don't "
                    "change these.</p>")
            columns = st.columns(2, gap="medium")
            for number in range(len(self.AI_FILES)):
                title, name, tag, use = self.AI_FILES[number]
                file_name = name + "." + CsvFormat.extension
                content = self._report_exporter.export(
                    {name: tables[number]}, CsvFormat())
                text = content.decode("utf-8-sig") if isinstance(
                    content, bytes) else content
                lines = text.splitlines()
                first = []
                for line in lines[:5]:
                    if len(line) > 90:
                        line = line[:90] + "…"
                    first.append(self._name(line))
                width = 0
                if len(tables[number]) > 0:
                    width = len(tables[number][0])
                with columns[number].container(key="bi-ai-card-" + name):
                    st.html('<span class="bi-tag">' + tag + '</span>'
                            '<div class="bi-ai-t">' + title + '</div>'
                            '<p class="bi-ai-p">' + use + '</p>'
                            '<pre class="bi-ai-pre">' + "\n".join(first)
                            + "\n…</pre>")
                    with st.container(horizontal=True,
                                      horizontal_alignment="distribute",
                                      vertical_alignment="center"):
                        st.caption(self._count(len(tables[number]), "row")
                                   + " · " + self._count(width, "column")
                                   + " · " + file_name)
                        if st.download_button(
                            "CSV", content, file_name=file_name,
                            mime=CsvFormat.mime_type,
                            icon=":material/download:",
                            key="download_" + name,
                            help=title + " (CSV)",
                        ):
                            self._log(ActivityLogger.EXPORTED, file_name)

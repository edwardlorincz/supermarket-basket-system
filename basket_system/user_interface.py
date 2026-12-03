"""The screen the user sees.

The UserInterface class draws the pages with Streamlit and passes on
what the user clicks. It holds no cleaning, checking or database logic:
it asks the other classes and shows what they return.

It has a top bar and eight pages: Overview on its own; Statistics,
Item links and SQL queries under Analyse, which only read; Records and
Dataset under Manage data, which can change baskets; and Export and
Activity log under Output.
"""

import os
from datetime import datetime

import streamlit as st

from basket_system.activity_logger import (
    ActivityLogger,
    ActivityLoggerError,
)
from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_analytics import (
    BasketAnalytics,
    BasketAnalyticsError,
)
from basket_system.basket_repository import BasketRepositoryError
from basket_system.data_loader import DataLoadError
from basket_system.database_manager import DatabaseManagerError
from basket_system.filter import Filter
from basket_system.report_exporter import CsvFormat, ExcelFormat
from basket_system.visualisation_service import VisualisationService


class UserInterface:
    """Draws the pages and passes the user's actions to the system."""

    SYSTEM_NAME = (
        "Supermarket Basket Data Management and AI-Ready Analytics System"
    )

    # The top bar: each menu and the pages under it, in order. Pages
    # under "" stand on their own; Streamlit puts them first.
    PAGE_GROUPS = [
        ("", ["Overview"]),
        ("Analyse", ["Statistics", "Item links", "SQL queries"]),
        ("Manage data", ["Records", "Dataset"]),
        ("Output", ["Export", "Activity log"]),
    ]

    # Each page's icon, from the Material icons built into Streamlit,
    # shown in the top bar and beside the page's title.
    PAGE_ICONS = {
        "Overview": "home",
        "Export": "download",
        "Statistics": "bar_chart",
        "Item links": "hub",
        "SQL queries": "database",
        "Records": "shopping_basket",
        "Dataset": "dataset",
        "Activity log": "history",
    }

    # Each menu's icon, also from the Material icons. Streamlit's top bar
    # has no setting for a menu's icon, so _page_style draws them.
    MENU_ICONS = {
        "Analyse": "query_stats",
        "Manage data": "edit_note",
        "Output": "output",
    }

    # The page shown when the program opens.
    FIRST_PAGE = "Overview"

    # The logo in the top bar's corner: the basket mark and "Basket".
    LOGO = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "static", "logo.svg",
    )

    # Streamlit leaves 128 px above each page's title, and its theme
    # file has no setting for it. This brings the title up to 20 px
    # under the 60 px top bar.
    TITLE_SPACING = (
        '[data-testid="stMainBlockContainer"] '
        "{ padding-top: 5rem !important; }"
    )

    # How a menu's icon is drawn before its name: in the icon font
    # Streamlit already uses for the pages' icons, at the same size and
    # colour.
    MENU_ICON_LOOK = (
        '[data-testid="stTopNavSection"] > span::before '
        '{ font-family: "Material Symbols Rounded"; font-size: 16px; '
        "color: rgba(236, 237, 239, 0.6); margin-right: 0.5rem; "
        "vertical-align: -0.2em; font-weight: 400; }"
    )

    CLEANING_RULES = [
        "Bad rows are left out and listed with their line number.",
        "Item names are trimmed and put in small letters.",
        "Repeated rows are counted as quantity, not thrown away.",
        "Dates are stored year first, so they sort in order.",
    ]

    # How dates are written inside the system, such as 2015-07-21.
    STORED_DATE = "%Y-%m-%d"

    # How many basket codes of each kind the reset pop-up lists.
    CODES_LISTED = 20

    # How tall the Records table is, in pixels.
    TABLE_HEIGHT = 560

    # How many levels of the search tree "How the ranking works" lists.
    TREE_LEVELS_SHOWN = 5

    # On the Statistics page, the table and the chart beside it.
    TABLE_AND_CHART = [1, 1.4]

    def __init__(self, settings, data_loader, input_validator, data_cleaner,
                 basket_repository, activity_logger, basket_analytics,
                 algorithm_service, visualisation_service, report_exporter):
        """Remember the objects the pages ask."""
        self._settings = settings
        self._data_loader = data_loader
        self._input_validator = input_validator
        self._data_cleaner = data_cleaner
        self._basket_repository = basket_repository
        self._activity_logger = activity_logger
        self._basket_analytics = basket_analytics
        self._algorithm_service = algorithm_service
        self._visualisation_service = visualisation_service
        self._report_exporter = report_exporter

    @staticmethod
    def show_start_up_error(message):
        """Show why the system could not start, and nothing else."""
        st.set_page_config(page_title=UserInterface.SYSTEM_NAME)
        st.title("The system could not start")
        st.error(message)

    def run(self):
        """Draw the top bar and the page the user is on."""
        st.set_page_config(page_title=self.SYSTEM_NAME, layout="wide")
        st.html(self._page_style())

        if "cleaning_report" not in st.session_state:
            self._start_up()
            # What the Records page remembers between clicks.
            st.session_state["filter"] = Filter()
            st.session_state["notice"] = None
            st.session_state["table_version"] = 0
            st.session_state["filters_version"] = 0
            st.session_state["form_version"] = 0
            # What the Statistics page remembers: a new number each time
            # a clicked bar has been applied (see _show_clickable_chart).
            st.session_state["click_version"] = 0
            # What the Item links page remembers: a new number each time
            # a clicked row has been applied, and the item to move to.
            st.session_state["related_version"] = 0
            st.session_state["links_next_item"] = None

        st.logo(self.LOGO)
        current_page = st.navigation(self._make_pages(), position="top")
        current_page.run()

    # Starting up and loading

    def _start_up(self):
        """Work out the cleaning report when the program opens.

        If the database is empty (the first time the program runs), the
        cleaned records are stored as well. A database that already
        holds baskets is never changed here.
        """
        st.session_state["cleaning_report"] = None
        st.session_state["problem"] = None
        first_start = False
        try:
            first_start = self._basket_repository.count_baskets() == 0
            records = self._clean_dataset_file()
            if first_start:
                self._basket_repository.replace_all_baskets(records)
                self._log(
                    ActivityLogger.DATASET_LOADED, self._load_detail(records)
                )
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.session_state["problem"] = str(error)
            if first_start:
                self._log(ActivityLogger.LOAD_FAILED, str(error))

    def _reset_to_dataset_file(self):
        """Replace everything in the database with the dataset file."""
        st.session_state["problem"] = None
        try:
            records = self._clean_dataset_file()
            self._basket_repository.replace_all_baskets(records)
            self._log(
                ActivityLogger.DATABASE_RESET, self._load_detail(records)
            )
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.session_state["problem"] = str(error)
            self._log(ActivityLogger.LOAD_FAILED, str(error))

    def _load_detail(self, records):
        """Return the log detail for a load: how many records, which file."""
        file_name = os.path.basename(self._settings.dataset_path)
        return self._number(len(records)) + " records from " + file_name

    def _log(self, action, detail):
        """Write one line to the activity log.

        If the log cannot be written, say so on the page; the action
        itself has already happened and is not undone.
        """
        try:
            self._activity_logger.log(action, detail)
        except ActivityLoggerError as error:
            if st.session_state["problem"] is None:
                st.session_state["problem"] = str(error)

    def _clean_dataset_file(self):
        """Read and clean the dataset file and keep the cleaning report.

        Returns the cleaned records. The database is not touched.
        """
        rows = self._data_loader.load()
        records = self._data_cleaner.clean(rows)

        # One list of every row that was not used: those the loader
        # could not read and those the cleaner rejected, in file order.
        lines_and_reasons = []
        for line, reason in self._data_loader.skipped:
            lines_and_reasons.append((line, reason))
        for line, reasons in self._data_cleaner.rejected:
            lines_and_reasons.append((line, "; ".join(reasons)))
        lines_and_reasons.sort()

        rows_left_out = []
        for line, reason in lines_and_reasons:
            rows_left_out.append({"Line": line, "Reason": reason})

        names_tidied = []
        for old_name, new_name, count in self._data_cleaner.name_changes:
            names_tidied.append({
                "In the file": '"' + old_name + '"',
                "Stored as": '"' + new_name + '"',
                "Rows": count,
            })

        st.session_state["cleaning_report"] = {
            "rows_in_file": self._data_loader.rows_read,
            "rows_left_out": rows_left_out,
            "repeats_merged": self._data_cleaner.repeats_merged,
            "records_kept": self._data_cleaner.records_produced,
            "names_tidied": names_tidied,
        }
        return records

    # The top bar

    def _make_pages(self):
        """Return the pages for the top bar, as a dictionary of menu
        name: its Streamlit pages, in the order of PAGE_GROUPS."""
        builders = {
            "Overview": self._overview_page,
            "Export": self._export_page,
            "Dataset": self._dataset_page,
            "Records": self._records_page,
            "Statistics": self._statistics_page,
            "Item links": self._item_links_page,
            "SQL queries": self._sql_page,
            "Activity log": self._activity_log_page,
        }

        menus = {}
        for heading, titles in self.PAGE_GROUPS:
            menus[heading] = []
            for title in titles:
                menus[heading].append(st.Page(
                    builders[title],
                    title=title,
                    icon=":material/" + self.PAGE_ICONS[title] + ":",
                    url_path=title.lower().replace(" ", "-"),
                    default=(title == self.FIRST_PAGE),
                ))
        return menus

    def _page_style(self):
        """Return the CSS the theme file cannot set: the space above
        each title, and an icon before each menu's name.

        CSS is beyond the lecture materials; it is part of the Streamlit
        exception. It relies on Streamlit's own names for parts of the
        page ("stTopNavSection"), which requirements.txt holds still by
        pinning the Streamlit version; if they changed, the icons would
        disappear and nothing would break.
        """
        rules = [self.TITLE_SPACING, self.MENU_ICON_LOOK]
        # The bar shows the pages with no menu first, then each menu, in
        # the order of PAGE_GROUPS; a menu is found by its place in it.
        place = 0
        for heading, titles in self.PAGE_GROUPS:
            if heading == "":
                place = place + len(titles)
        for heading, titles in self.PAGE_GROUPS:
            if heading != "":
                place = place + 1
                rules.append(
                    ":nth-child(" + str(place) + ") > [aria-haspopup] > "
                    '[data-testid="stTopNavSection"] > span::before '
                    '{ content: "' + self.MENU_ICONS[heading] + '"; }'
                )
        return "<style>" + " ".join(rules) + "</style>"

    def _page_title(self, title):
        """Return a page's title with its icon on a blue tile before it,
        written for st.title."""
        return (":blue-background[:material/" + self.PAGE_ICONS[title]
                + ":] " + title)

    # The Overview page

    # How many items the Overview's chart of most purchased items shows.
    OVERVIEW_ITEMS = 10
    # The (?) hints on the two counts of records.
    RECORDS_HINT = ("Every item bought, counting a repeat in the same "
                    "basket again. Matches the rows in the dataset file.")
    BASKET_LINES_HINT = ("One line per item in a basket. A repeated item "
                         "is one line with a quantity.")

    def _overview_page(self):
        """Show the five totals, the key findings and two charts, from
        the whole dataset."""
        st.title(self._page_title("Overview"))
        if st.session_state["problem"] is not None:
            st.warning(
                st.session_state["problem"] + " The Dataset page has the "
                "details."
            )
        everything = Filter()
        try:
            totals = self._basket_analytics.filter_totals(everything)
            if totals["baskets"] == 0:
                st.info("There are no baskets in the database yet.")
                return
            findings = self._report_exporter.key_findings()
            months = self._basket_analytics.activity(everything,
                                                     BasketAnalytics.MONTH)
            items = self._algorithm_service.item_statistics(
                everything, None, None, self.OVERVIEW_ITEMS
            )
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(str(error))
            return

        st.caption(self.SYSTEM_NAME)
        st.badge("Every basket", icon=":material/select_all:")
        boxes = st.columns(5)
        boxes[0].metric("Records", self._number(totals["records"]),
                        help=self.RECORDS_HINT, border=True)
        boxes[1].metric("Basket lines",
                        self._number(totals["basket_lines"]),
                        help=self.BASKET_LINES_HINT, border=True)
        boxes[2].metric("Members", self._number(totals["members"]),
                        border=True)
        boxes[3].metric("Items", self._number(totals["items"]),
                        border=True)
        boxes[4].metric("Baskets", self._number(totals["baskets"]),
                        border=True)

        with st.container(border=True):
            st.subheader("Key findings")
            st.dataframe(findings, hide_index=True, width="stretch")
            self._download_button(findings, "key findings", False)

        month_column, items_column = st.columns(2)
        with month_column.container(border=True):
            st.subheader("Baskets per month")
            self._show_chart(self._visualisation_service.activity_chart(
                months, BasketAnalytics.MONTH
            ))
        with items_column.container(border=True):
            st.subheader("Most purchased items")
            self._show_chart(
                self._visualisation_service.most_purchased_chart(
                    items["most_purchased"]
                )
            )

    # The Export page

    # The name of the full report's file.
    REPORT_FILE = "basket-report"

    def _export_page(self):
        """Offer the full report as Excel, or one section as CSV."""
        st.title(self._page_title("Export"))
        st.badge("Every basket", icon=":material/select_all:")
        st.caption(
            "The filters on Records and Statistics do not apply here."
        )
        try:
            sections = self._report_exporter.report_sections()
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(str(error))
            return

        with st.container(border=True):
            st.subheader("Full report")
            st.write(
                "Every statistic in one Excel file, a sheet each: "
                + ", ".join(sections) + "."
            )
            file_name = self.REPORT_FILE + "." + ExcelFormat.extension
            if st.download_button(
                "Download full report (Excel)",
                self._report_exporter.export(sections, ExcelFormat()),
                file_name=file_name, mime=ExcelFormat.mime_type,
                icon=":material/download:", type="primary",
            ):
                self._log(ActivityLogger.EXPORTED, file_name)

        with st.container(border=True):
            st.subheader("One section as CSV")
            st.write("A CSV file holds one table, so choose the section.")
            with st.columns(3)[0]:
                name = st.selectbox("Section", list(sections),
                                    key="export_section")
                self._download_button(sections[name], name, False)

    # The Activity log page

    def _activity_log_page(self):
        """Show every line of the activity log, newest first: a count of
        each kind of action, and a list to show one kind."""
        st.title(self._page_title("Activity log"))
        st.caption(
            "Every change, download, query, load and reset, newest first, "
            "from " + os.path.basename(self._settings.log_path) + "."
        )
        kinds = list(ActivityLogger.KINDS)
        try:
            everything = self._activity_logger.entries()
            counts = []
            for kind in kinds:
                counts.append(len(self._activity_logger.entries(
                    ActivityLogger.KINDS[kind]
                )))
        except ActivityLoggerError as error:
            st.error(str(error))
            return
        if len(everything) == 0:
            st.info("Nothing has been logged yet.")
            return

        boxes = st.columns(len(kinds))
        for number in range(len(kinds)):
            boxes[number].metric(kinds[number],
                                 self._number(counts[number]), border=True)

        show = st.columns(3)[0].selectbox("Show", ["All"] + kinds,
                                          key="log_show")
        shown = everything
        name = "activity log"
        if show != "All":
            shown = self._activity_logger.entries(ActivityLogger.KINDS[show])
            name = name + " " + show
        if len(shown) == 0:
            st.info("Nothing of this kind is in the log yet.")
            return

        with st.container(border=True):
            table = []
            # The file keeps the exact time, with seconds, as stored.
            download = []
            for entry in shown:
                table.append({"When": self._shown_time(entry["when"]),
                              "Action": entry["action"],
                              "Detail": entry["detail"]})
                download.append({
                    "When": entry["when"].strftime(ActivityLogger.TIME_FORMAT),
                    "Action": entry["action"],
                    "Detail": entry["detail"],
                })
            st.dataframe(table, hide_index=True, width="stretch",
                         height=self.TABLE_HEIGHT)
            st.caption(self._count(len(shown), "line"))
            self._download_button(download, name, False)

    def _shown_time(self, when):
        """Return a date and time in words, such as "1 December 2026,
        22:21", as the Dataset and Activity log pages show it."""
        # The day of the month without a leading 0, such as "1", not "01".
        return str(when.day) + when.strftime(" %B %Y, %H:%M")

    # The Dataset page

    def _dataset_page(self):
        """Show what cleaning the dataset file found, and the Reset button."""
        file_name = os.path.basename(self._settings.dataset_path)

        # The title on the left and the button on the right, in one row.
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
        ):
            st.title(self._page_title("Dataset"), width="content")
            if st.button(
                "Reset to dataset file",
                type="primary",
                icon=":material/refresh:",
                width="content",
            ):
                self._ask_before_resetting()
        st.caption(file_name + " · " + self._last_loaded())

        if st.session_state["problem"] is not None:
            st.error(st.session_state["problem"])

        report = st.session_state["cleaning_report"]
        if report is None:
            st.info(
                "The cleaning report cannot be shown because the dataset "
                "file could not be read. Baskets already in the database "
                "are not affected."
            )
            return

        self._show_verdict(report)
        with st.container(border=True):
            self._show_totals(report)
        with st.container(border=True):
            self._show_names_tidied(report)
        with st.container(border=True):
            self._show_rows_left_out(report)

        with st.expander("How the data is cleaned"):
            st.write(
                "Cleaning is automatic. It runs every time the dataset "
                "is loaded."
            )
            for rule in self.CLEANING_RULES:
                st.markdown("- " + rule)

    def _last_loaded(self):
        """Return the "Last loaded" line, read from the activity log."""
        loads = [ActivityLogger.DATASET_LOADED, ActivityLogger.DATABASE_RESET]
        try:
            when = self._activity_logger.last_time(loads)
        except ActivityLoggerError:
            when = None
        if when is None:
            return "Last loaded: not recorded"
        return "Last loaded: " + self._shown_time(when)

    def _show_verdict(self, report):
        """Say in one line whether every row of the file was used."""
        left_out = len(report["rows_left_out"])
        if left_out == 0:
            st.success(
                "The dataset is clean. Every row was used.",
                icon=":material/check_circle:",
            )
        elif left_out == 1:
            st.warning(
                "1 row was left out and needs fixing in the file. It is "
                "listed below.",
                icon=":material/warning:",
            )
        else:
            st.warning(
                self._number(left_out) + " rows were left out and need "
                "fixing in the file. They are listed below.",
                icon=":material/warning:",
            )

    def _show_totals(self, report):
        """Show the four totals and the line that proves they add up."""
        st.subheader("What cleaning the dataset file found")

        rows_in_file = self._number(report["rows_in_file"])
        left_out = self._number(len(report["rows_left_out"]))
        merged = self._number(report["repeats_merged"])
        kept = self._number(report["records_kept"])

        columns = st.columns(4)
        columns[0].metric("Rows in the file", rows_in_file, border=True)
        columns[1].metric("Rows left out", left_out, border=True)
        columns[2].metric("Repeats merged", merged, border=True)
        columns[3].metric("Basket lines kept", kept, border=True)

        st.caption(
            kept + " kept + " + merged + " merged + " + left_out
            + " left out = " + rows_in_file + " rows"
        )

    def _show_names_tidied(self, report):
        """List the item names that were changed, and how many rows each."""
        st.subheader("Item names tidied")
        if len(report["names_tidied"]) == 0:
            st.write("No item names needed tidying.")
        else:
            st.dataframe(
                report["names_tidied"], hide_index=True, width="stretch"
            )

    def _show_rows_left_out(self, report):
        """List each row that was not used, with its line and the reason."""
        st.subheader("Rows left out")
        if len(report["rows_left_out"]) == 0:
            st.write("No rows were left out.")
        else:
            st.dataframe(
                report["rows_left_out"], hide_index=True, width="stretch"
            )

    def _ask_before_resetting(self):
        """Open the pop-up that asks the user to confirm a reset."""
        ask = st.dialog("Reset to dataset file")(self._reset_pop_up)
        ask()

    def _reset_pop_up(self):
        """Say exactly what a reset will do; reset only on Confirm."""
        try:
            records = self._clean_dataset_file()
            differences = self._basket_repository.differences_from(records)
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.error(str(error))
            st.write("The database cannot be reset, so nothing will change.")
            if st.button("Close", width="stretch"):
                st.rerun()
            return

        to_remove = differences["to_remove"]
        to_replace = differences["to_replace"]
        to_add = differences["to_add"]

        st.write("This resets the database to the dataset file.")
        if len(to_remove) + len(to_replace) + len(to_add) == 0:
            st.write(
                "The database already matches the dataset file. "
                "Resetting will change nothing."
            )
        self._show_codes(
            to_remove, "in the database but not in the file",
            "will be removed",
        )
        self._show_codes(
            to_replace, "different from the file",
            "will be replaced with the file's version",
        )
        self._show_codes(
            to_add, "in the file but not in the database", "will be added"
        )

        confirm_column, cancel_column = st.columns(2)
        if confirm_column.button("Confirm", type="primary", width="stretch"):
            self._reset_to_dataset_file()
            st.session_state["table_version"] += 1
            st.rerun()
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    def _show_codes(self, codes, where, what_happens):
        """Show one line of the reset warning and the baskets it covers.

        Nothing is shown when codes is empty. Only the first few codes
        are listed, with a count of the rest.
        """
        if len(codes) == 0:
            return
        if len(codes) == 1:
            st.markdown(
                "**1 basket** is " + where + ". It " + what_happens + "."
            )
        else:
            st.markdown(
                "**" + self._number(len(codes)) + " baskets** are " + where
                + ". They " + what_happens + "."
            )
        listed = ", ".join(codes[:self.CODES_LISTED])
        if len(codes) > self.CODES_LISTED:
            more = len(codes) - self.CODES_LISTED
            listed = listed + " and " + self._number(more) + " more"
        st.caption(listed)

    # The Records page

    def _records_page(self):
        """Show the baskets, the Filters bar and the three basket actions."""
        with st.container(
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
        ):
            st.title(self._page_title("Records"), width="content")
            if st.button(
                "Add basket",
                type="primary",
                icon=":material/add:",
                width="content",
            ):
                self._open_basket_form(None)

        # Always there, so the rest of the page keeps its place whether
        # or not there is something to say.
        with st.container():
            if st.session_state["notice"] is not None:
                st.success(st.session_state["notice"])
                st.session_state["notice"] = None

        try:
            self._filters_bar()
            baskets = self._basket_repository.find_baskets(
                st.session_state["filter"]
            )
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(str(error))
            return

        if len(baskets) == 0:
            if st.session_state["filter"].is_empty():
                st.info("There are no baskets in the database.")
            else:
                st.info("No baskets pass these filters.")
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
            height=self.TABLE_HEIGHT,
            on_select="rerun",
            selection_mode="single-cell",
            key=table_key,
        )
        st.caption(
            self._count(len(baskets), "basket")
            + ". Click a basket to see its items."
        )
        self._download_button(rows, "baskets", True)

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
                    self._open_basket_form(basket)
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
            try:
                self._basket_repository.delete_basket(basket["basket_code"])
            except (BasketRepositoryError, DatabaseManagerError,
                    ActivityLoggerError) as error:
                st.error(str(error))
                return
            self._basket_was_changed(
                "Basket " + basket["basket_code"] + " was deleted."
            )
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    def _basket_was_changed(self, notice):
        """Go back to the Records page and say what was done."""
        st.session_state["notice"] = notice
        # A new table, so the old row is no longer selected.
        st.session_state["table_version"] += 1
        st.rerun()

    # The Filters bar

    def _filters_bar(self):
        """Show the Filters bar, and apply the choices when asked."""
        current = st.session_state["filter"]
        key = "filters_" + str(st.session_state["filters_version"]) + "_"
        any_choice = "Any"

        label = "Filters"
        if not current.is_empty():
            label = "Filters · " + current.describe()

        item_choices = [any_choice] + self._basket_repository.item_names()
        year_choices = [any_choice]
        for year in self._basket_repository.years():
            year_choices.append(str(year))
        month_choices = [any_choice] + Filter.MONTHS

        # Each field starts at what is applied now. Records and
        # Statistics share the filters, and a page's fields start afresh
        # when the user comes to it, so without this a field could look
        # empty while its filter is still applied.
        member_start = ""
        if current.member_number is not None:
            member_start = str(current.member_number)
        item_start = 0
        if current.item in item_choices:
            item_start = item_choices.index(current.item)
        month_start = 0
        if current.month is not None:
            month_start = current.month
        year_start = 0
        if str(current.year) in year_choices:
            year_start = year_choices.index(str(current.year))

        # A form, so the choices are sent together when a button is
        # pressed and not one at a time as they are typed.
        with st.expander(label), st.form(key + "form", border=False):
            first_row = st.columns(4)
            member_text = first_row[0].text_input(
                "Member number", value=member_start, placeholder=any_choice,
                key=key + "member",
            )
            item_choice = first_row[1].selectbox(
                "Item", item_choices, index=item_start, key=key + "item"
            )
            month_choice = first_row[2].selectbox(
                "Month", month_choices, index=month_start, key=key + "month"
            )
            year_choice = first_row[3].selectbox(
                "Year", year_choices, index=year_start, key=key + "year"
            )

            second_row = st.columns(4)
            date_from = second_row[0].date_input(
                "Date from", value=self._picker_date(current.date_from),
                format="YYYY-MM-DD",
                min_value="2000-01-01", max_value="today", key=key + "from",
            )
            date_to = second_row[1].date_input(
                "Date to", value=self._picker_date(current.date_to),
                format="YYYY-MM-DD",
                min_value="2000-01-01", max_value="today", key=key + "to",
            )
            smallest = second_row[2].number_input(
                "Smallest basket", value=current.smallest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "smallest",
            )
            largest = second_row[3].number_input(
                "Largest basket", value=current.largest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "largest",
            )

            with st.container(horizontal=True, horizontal_alignment="right"):
                clear = st.form_submit_button(
                    "Clear filters", width="content"
                )
                apply = st.form_submit_button(
                    "Apply", type="primary", width="content"
                )

            if clear:
                st.session_state["filter"] = Filter()
                # New keys give every field back its empty starting value.
                st.session_state["filters_version"] += 1
                st.session_state["table_version"] += 1
                st.rerun()

            if apply:
                problems = []

                member_number = None
                if member_text.strip() != "":
                    reason = self._input_validator.check_member_number(
                        member_text
                    )
                    if reason is None:
                        member_number = int(member_text.strip())
                    else:
                        problems.append(reason)

                from_text = self._stored_date(date_from)
                to_text = self._stored_date(date_to)
                reason = self._input_validator.check_date_order(
                    from_text, to_text
                )
                if reason is not None:
                    problems.append(reason)
                reason = self._input_validator.check_basket_sizes(
                    smallest, largest
                )
                if reason is not None:
                    problems.append(reason)

                if len(problems) > 0:
                    for problem in problems:
                        st.error(problem)
                    return

                item = None
                if item_choice != any_choice:
                    item = item_choice
                month = None
                if month_choice != any_choice:
                    month = Filter.MONTHS.index(month_choice) + 1
                year = None
                if year_choice != any_choice:
                    year = int(year_choice)

                st.session_state["filter"] = Filter(
                    member_number=member_number, item=item,
                    date_from=from_text, date_to=to_text, month=month,
                    year=year, smallest_basket=smallest,
                    largest_basket=largest,
                )
                st.session_state["table_version"] += 1
                st.rerun()

    def _picker_date(self, text):
        """Return YYYY-MM-DD text as a date for a date picker, or None."""
        if text is None:
            return None
        return datetime.strptime(text, self.STORED_DATE).date()

    def _stored_date(self, chosen_date):
        """Return a date from a date picker as YYYY-MM-DD text, or None."""
        if chosen_date is None:
            return None
        return chosen_date.strftime(self.STORED_DATE)

    # The Add and Update form

    def _open_basket_form(self, basket):
        """Open the form: empty to add a basket, filled in to update one."""
        version = st.session_state["form_version"] + 1
        st.session_state["form_version"] = version
        key = "form_" + str(version) + "_"

        # Each item line has a number; the form remembers which exist.
        if basket is None:
            title = "Add basket"
            code = None
            st.session_state["form_lines"] = [0]
        else:
            title = "Update basket " + basket["basket_code"]
            code = basket["basket_code"]
            st.session_state[key + "member"] = str(basket["member_number"])
            st.session_state[key + "date"] = datetime.strptime(
                basket["date"], self.STORED_DATE
            )
            line_numbers = []
            for number, line in enumerate(basket["items"]):
                st.session_state[key + "item_" + str(number)] = line["item"]
                st.session_state[key + "quantity_" + str(number)] = (
                    line["quantity"]
                )
                line_numbers.append(number)
            st.session_state["form_lines"] = line_numbers

        st.session_state["form_waiting"] = None
        ask = st.dialog(title)(self._basket_form)
        ask(code)

    def _basket_form(self, basket_code):
        """The Add / Update form. basket_code is None when adding."""
        key = "form_" + str(st.session_state["form_version"]) + "_"

        # A basket with a new item waits here for the user to confirm.
        waiting = st.session_state["form_waiting"]
        if waiting is not None:
            new_names = '", "'.join(waiting["new_names"])
            if len(waiting["new_names"]) == 1:
                st.warning('This adds a new item: "' + new_names + '"')
            else:
                st.warning('This adds new items: "' + new_names + '"')
            confirm_column, back_column = st.columns(2)
            if confirm_column.button(
                "Confirm", type="primary", width="stretch"
            ):
                self._save_basket(basket_code, waiting)
            if back_column.button("Go back", width="stretch"):
                st.session_state["form_waiting"] = None
                st.rerun(scope="fragment")
            return

        member_text = st.text_input("Member number", key=key + "member")
        if key + "date" in st.session_state:
            chosen_date = st.date_input(
                "Date", format="YYYY-MM-DD", min_value="2000-01-01",
                max_value="today", key=key + "date",
            )
        else:
            chosen_date = st.date_input(
                "Date", value=None, format="YYYY-MM-DD",
                min_value="2000-01-01", max_value="today", key=key + "date",
            )

        st.caption("Items and quantities")
        item_names = self._basket_repository.item_names()
        line_numbers = st.session_state["form_lines"]
        entered = []
        for number in line_numbers:
            item_key = key + "item_" + str(number)
            quantity_key = key + "quantity_" + str(number)
            if quantity_key not in st.session_state:
                st.session_state[quantity_key] = 1

            columns = st.columns([6, 3, 1], vertical_alignment="bottom")
            name = columns[0].selectbox(
                "Item", item_names, index=None,
                placeholder="Choose or type an item",
                accept_new_options=True, key=item_key,
                label_visibility="collapsed",
            )
            quantity = columns[1].number_input(
                "Quantity", min_value=1, step=1, key=quantity_key,
                label_visibility="collapsed",
            )
            if columns[2].button(
                "", icon=":material/close:", key=key + "remove_" + str(number),
                disabled=(len(line_numbers) == 1), help="Remove this item",
            ):
                line_numbers.remove(number)
                st.rerun(scope="fragment")
            entered.append((name, quantity))

        if st.button("Add another item", icon=":material/add:"):
            line_numbers.append(max(line_numbers) + 1)
            st.rerun(scope="fragment")

        save_column, cancel_column = st.columns(2)
        if save_column.button("Save", type="primary", width="stretch"):
            self._check_and_save(
                basket_code, member_text, chosen_date, entered, item_names
            )
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    def _check_and_save(self, basket_code, member_text, chosen_date,
                        entered, item_names):
        """Check what was typed in the form; save it if every value is valid.

        A problem is shown in the form and nothing is saved. A basket
        with an item the system has not seen waits for confirmation.
        """
        problems = []

        reason = self._input_validator.check_member_number(member_text)
        if reason is not None:
            problems.append(reason)

        if chosen_date is None:
            problems.append("Date must not be empty")
        else:
            date_text = self._stored_date(chosen_date)
            reason = self._input_validator.check_date(
                date_text, self.STORED_DATE
            )
            if reason is not None:
                problems.append(reason)

        items = []
        new_names = []
        for name, quantity in entered:
            if name is None:
                name = ""
            # The same tidying the dataset file gets.
            name = self._data_cleaner.tidy_item_name(name)
            reason = self._input_validator.check_item_name(name)
            if reason is not None:
                problems.append(reason)
                continue
            items.append((name, int(quantity)))
            if name not in item_names and name not in new_names:
                new_names.append(name)

        if len(problems) > 0:
            for problem in problems:
                st.error(problem)
            return

        basket = {
            "member_number": int(member_text.strip()),
            "date": date_text,
            "items": items,
            "new_names": new_names,
        }
        if len(new_names) > 0:
            st.session_state["form_waiting"] = basket
            st.rerun(scope="fragment")
        self._save_basket(basket_code, basket)

    def _save_basket(self, basket_code, basket):
        """Save the checked basket: a new one, or a change to basket_code."""
        try:
            if basket_code is None:
                self._basket_repository.add_basket(
                    basket["member_number"], basket["date"], basket["items"]
                )
                notice = "The basket was added."
            else:
                self._basket_repository.update_basket(
                    basket_code, basket["member_number"], basket["date"],
                    basket["items"],
                )
                notice = "Basket " + basket_code + " was updated."
        except (BasketRepositoryError, DatabaseManagerError,
                ActivityLoggerError) as error:
            st.error(str(error))
            return
        self._basket_was_changed(notice)

    # The SQL queries page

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

    def _sql_page(self):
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
        if result is None:
            return
        rows = []
        for row in result["rows"]:
            line = {}
            for number in range(len(result["columns"])):
                line[result["columns"][number]] = row[number]
            rows.append(line)
        with st.container(border=True):
            st.dataframe(rows, hide_index=True, width="stretch")
            st.caption(self._count(len(rows), "row"))
            self._download_button(rows, "sql result", False)

    def _use_example(self):
        """Put the picked example query in the query box."""
        example = st.session_state["sql_example"]
        if example is not None:
            st.session_state["sql_text"] = self.EXAMPLE_QUERIES[example]

    def _run_query(self, query):
        """Check and run query, keep its result, and log it."""
        st.session_state["sql_result"] = None
        reason = self._input_validator.check_select_query(query)
        if reason is not None:
            st.error(reason)
            return
        try:
            result = self._basket_repository.run_select(query)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(str(error))
            return
        st.session_state["sql_result"] = result
        # The query on one line, cut short, and how many rows it gave.
        short = " ".join(query.split())
        if len(short) > 60:
            short = short[:60] + "..."
        self._log(ActivityLogger.SQL_RUN,
                  short + " (" + self._count(len(result["rows"]), "row")
                  + ")")

    # The Item links page

    # The item the page starts on: the best-seller everyone knows.
    FIRST_ITEM = "whole milk"

    def _item_links_page(self):
        """Show which items go with the chosen item, from the item
        graph. Every basket is used: the filters do not apply here."""
        st.title(self._page_title("Item links"))
        st.badge("Every basket", icon=":material/select_all:")
        st.caption(
            "The filters on Records and Statistics do not apply here."
        )
        try:
            items = self._basket_repository.item_names()
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(str(error))
            return
        if len(items) == 0:
            st.info("There are no items in the database.")
            return

        # A row clicked in the Related items table moves the page to
        # that item.
        # The picker cannot be changed once drawn, so the clicked item is
        # kept until the page is drawn again, then set here.
        if st.session_state["links_next_item"] is not None:
            st.session_state["links_item"] = (
                st.session_state["links_next_item"]
            )
            st.session_state["links_next_item"] = None
        start = 0
        if self.FIRST_ITEM in items:
            start = items.index(self.FIRST_ITEM)

        boxes = st.columns(3)
        item = boxes[0].selectbox("Item", items, index=start,
                                  key="links_item")
        rows = boxes[1].number_input(
            "Rows", min_value=1, max_value=20,
            value=self._settings.starting_rows, step=1, key="links_rows",
        )
        try:
            links = self._algorithm_service.item_links(item, rows)
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(str(error))
            return

        with st.container(border=True):
            self._also_bought(item, links["also_bought"])
        with st.container(border=True):
            self._related_items(item, links["related"])
        with st.container(border=True):
            self._combinations(links["combinations"])
        with st.expander("How the item graph works"):
            self._how_the_graph_works(item, links["facts"])

    def _also_bought(self, item, also_bought):
        """Show what customers who bought item also bought, by lift."""
        st.subheader("Customers who bought " + item + " also bought")
        minimum = str(self._settings.link_minimum)
        if len(also_bought) == 0:
            st.write(
                item[0].upper() + item[1:] + " is not bought with any item "
                "in " + minimum + " or more baskets, so there is nothing "
                "reliable to rank."
            )
            return
        table = []
        for row in also_bought:
            table.append({
                "Item": row["item"],
                "Baskets together": row["together"],
                "Confidence": str(row["confidence"]) + "%",
                "Lift": row["lift"],
            })
        with st.columns(self.TABLE_AND_CHART)[0]:
            st.dataframe(table, hide_index=True, width="stretch")
            self._download_button(table, "also bought with " + item, False)
        st.caption(
            "Lift above 1: bought together more often than chance. "
            "Confidence: the share of " + item + "'s baskets that also "
            "hold the item. Only items bought together in " + minimum
            + " or more baskets."
        )

    def _related_items(self, item, related):
        """Show the breadth-first search from item: a table beside the
        rings chart. Clicking a row moves the page to that item."""
        st.subheader("Related items")
        if len(related) == 0:
            st.write(
                "No item is strongly linked to " + item + " (a lift of "
                "at least " + str(self._settings.strong_lift) + " from "
                + str(self._settings.link_minimum) + " or more baskets)."
            )
            return
        st.caption(
            "Found by breadth-first search over strong links: step 1 is "
            "strongly linked to " + item + ", step 2 to a step-1 item."
        )
        table_column, chart_column = st.columns(self.TABLE_AND_CHART)
        with table_column:
            table = []
            for row in related:
                table.append({
                    "Item": row["item"],
                    "Step": row["step"],
                    "Linked through": row["through"],
                    "Lift": row["lift"],
                })
            key = "related_" + str(st.session_state["related_version"])
            event = st.dataframe(table, hide_index=True, width="stretch",
                                 on_select="rerun",
                                 selection_mode="single-row", key=key)
            st.caption("Click an item in the table to move to it.")
            self._download_button(table, "related to " + item, False)
        with chart_column:
            # Its own size, not the column's, so the rings stay round.
            # (Its dots cannot be clicked: Streamlit does not yet report
            # clicks on a chart made of several layers.)
            st.altair_chart(
                self._visualisation_service.related_items_chart(item,
                                                                related),
                use_container_width=False,
            )

        chosen = event["selection"]["rows"]
        if len(chosen) == 0:
            return
        # Applied once: the table then gets a new key, so the click it
        # remembers is not applied again on the next redraw.
        st.session_state["links_next_item"] = related[chosen[0]]["item"]
        st.session_state["related_version"] += 1
        st.rerun()

    def _combinations(self, combinations):
        """Show the pairs bought together in the most baskets."""
        st.subheader("Common item combinations, across all baskets")
        table = []
        for row in combinations:
            table.append({
                "Pair": row["first"] + " + " + row["second"],
                "Baskets together": row["together"],
                "% of all baskets": self._visualisation_service.share_text(
                    row["share"]
                ),
                "Lift": row["lift"],
            })
        with st.columns(self.TABLE_AND_CHART)[0]:
            st.dataframe(table, hide_index=True, width="stretch")
            self._download_button(table, "common combinations", False)
        st.caption(
            "The most common pairs are mostly best-sellers bought "
            "together by chance: a lift below 1 means less often than "
            "chance."
        )

    def _how_the_graph_works(self, item, facts):
        """Explain the item graph and the search, with live figures."""
        st.write(
            "Every item is a point (a node) in a graph, and every pair of "
            "items bought in the same basket is joined by a link (an "
            "edge). A link's weight is the number of baskets that hold "
            "both items. The graph is kept as an adjacency list: a "
            "dictionary giving each item its linked items and weights."
        )
        st.write(
            "This graph holds " + self._count(facts["items"], "item")
            + " joined by " + self._count(facts["pairs"], "pair") + ". "
            + self._count(facts["strong_links"], "link") + " are strong "
            "(a lift of at least " + str(self._settings.strong_lift)
            + " from " + str(self._settings.link_minimum) + " or more "
            "baskets). " + item[0].upper() + item[1:] + " is bought with "
            + self._count(facts["degree"], "different item") + "."
        )
        st.write(
            "Related items are found by breadth-first search: start at "
            "the chosen item, visit every strong link (step 1), then the "
            "strong links of those items (step 2), using a queue so items "
            "are visited one step at a time and a record so none is "
            "visited twice. The strongest links are visited first."
        )
        st.write(
            "Building the graph takes about k x k steps for a basket of "
            "k items (most baskets have 2), and the search looks at each "
            "item and link at most once: O(items + links)."
        )

    # The Statistics page

    def _statistics_page(self):
        """Show the four Statistics tabs for the baskets that pass the
        filters. The filters are the same ones the Records page uses."""
        st.title(self._page_title("Statistics"))
        try:
            self._filters_bar()
            basket_filter = st.session_state["filter"]
            totals = self._basket_analytics.filter_totals(basket_filter)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(str(error))
            return

        if totals["baskets"] == 0:
            if basket_filter.is_empty():
                st.info("There are no baskets in the database.")
            else:
                st.info("No baskets pass these filters.")
            return

        context = (
            "Counting " + self._count(totals["baskets"], "basket")
            + " from " + self._count(totals["members"], "member")
        )
        if not basket_filter.is_empty():
            st.badge("Filtered", icon=":material/filter_alt:")
            context = context + " · " + basket_filter.describe()
        st.caption(context)

        tabs = st.tabs(["Items", "Members", "Baskets", "Activity"])
        drawers = [self._items_tab, self._members_tab, self._baskets_tab,
                   self._activity_tab]
        for number in range(len(tabs)):
            with tabs[number]:
                try:
                    drawers[number](basket_filter)
                except (BasketRepositoryError, DatabaseManagerError,
                        BasketAnalyticsError, AlgorithmServiceError) as error:
                    # Shown under the boxes, and nothing else on the tab.
                    st.error(str(error))

    def _items_tab(self, basket_filter):
        """Show the most and least purchased items, from the search tree."""
        boxes = st.columns(3)
        rows = boxes[0].number_input(
            "Rows", min_value=1, max_value=20,
            value=self._settings.starting_rows,
            step=1, key="items_rows",
        )
        fewest = boxes[1].number_input(
            "Fewest baskets", value=None, min_value=1, step=1,
            placeholder="Any", key="items_fewest",
        )
        most = boxes[2].number_input(
            "Most baskets", value=None, min_value=1, step=1,
            placeholder="Any", key="items_most",
        )
        result = self._algorithm_service.item_statistics(
            basket_filter, fewest, most, rows
        )

        in_range = result["items_in_range"]
        st.caption(
            self._number(in_range) + " of " + self._count(result["items"],
                                                          "item")
            + ". An item's count is the number of baskets it is in."
        )
        if basket_filter.item is not None:
            st.caption(
                "Only baskets containing " + basket_filter.item + " are "
                "counted, so " + basket_filter.item + " is in 100% of them."
            )
        if in_range == 0:
            st.info("No items are in this range.")
            return
        if in_range <= rows:
            st.caption(
                "Only " + self._count(in_range, "item") + " to show, so "
                "both lists hold the same items in opposite orders."
            )

        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                st.subheader("Most purchased")
                table = self._item_rows(result["most_purchased"])
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "most purchased", True)
            with chart_column:
                self._show_clickable_chart(
                    self._visualisation_service.most_purchased_chart(
                        result["most_purchased"]
                    ),
                    "Item",
                )

        with st.container(border=True):
            table_column = st.columns(self.TABLE_AND_CHART)[0]
            with table_column:
                st.subheader("Least purchased")
                table = self._item_rows(result["least_purchased"])
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "least purchased", True)

        with st.expander("How the ranking works"):
            self._how_the_ranking_works(result)

    def _item_rows(self, rows):
        """Return item rows as table rows, with the share as text."""
        table = []
        for row in rows:
            table.append({
                "Item": row["item"],
                "Baskets": row["baskets"],
                "% of baskets": self._visualisation_service.share_text(
                    row["share"]
                ),
                "Quantity": row["quantity"],
            })
        return table

    def _how_the_ranking_works(self, result):
        """Explain the search tree, using the tree just built."""
        st.write(
            "The items are kept in a binary search tree. Each node is a "
            "number of baskets, and items bought in the same number of "
            "baskets share a node. Smaller counts go to the left and "
            "larger ones to the right, so reading the tree from left to "
            "right (an in-order walk) gives the items from least to most "
            "purchased. Both lists above come from that one walk."
        )
        st.write(
            "This tree holds " + self._count(result["worst_height"],
                                             "different count")
            + " in " + self._count(result["height"], "level") + ". The "
            "fewest possible is " + str(result["best_height"]) + ". If "
            "the counts had been added smallest first, the tree would "
            "have " + str(result["worst_height"]) + " levels, one per "
            "count, and would work like a list. Adding the items in name "
            "order keeps it close to the fewest."
        )
        levels = []
        for number in range(len(result["levels"])):
            if number == self.TREE_LEVELS_SHOWN:
                break
            counts = []
            for count in result["levels"][number]:
                counts.append(self._number(count))
            levels.append({"Level": number + 1, "Counts": ", ".join(counts)})
        st.caption("The top of the tree, level by level:")
        st.dataframe(levels, hide_index=True, width="stretch")

    def _members_tab(self, basket_filter):
        """Show the most active members, how many baskets members have,
        and the repeat purchases."""
        rows = st.columns(3)[0].number_input(
            "Rows", min_value=1, max_value=20,
            value=self._settings.starting_rows,
            step=1, key="members_rows",
        )
        members = self._basket_analytics.most_active_members(
            basket_filter, rows
        )
        repeats = self._basket_analytics.repeat_purchases(basket_filter, rows)

        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                st.subheader("Most active members")
                table = []
                for member in members:
                    table.append({
                        "Member": str(member["member_number"]),
                        "Baskets": member["baskets"],
                        "Items bought": member["items_bought"],
                    })
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "most active members", True)
            with chart_column:
                self._show_clickable_chart(
                    self._visualisation_service.most_active_members_chart(
                        members
                    ),
                    "Member",
                )

        per_member = self._basket_analytics.baskets_per_member(basket_filter)
        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                st.subheader("Baskets per member")
                table = []
                for row in per_member:
                    table.append({
                        "Baskets": row["baskets"],
                        "Members": row["members"],
                        "% of members": self._visualisation_service.share_text(
                            row["share"]
                        ),
                    })
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "baskets per member", True)
            with chart_column:
                self._show_chart(
                    self._visualisation_service.baskets_per_member_chart(
                        per_member
                    )
                )

        with st.container(border=True):
            table_column = st.columns(self.TABLE_AND_CHART)[0]
            with table_column:
                st.subheader("Repeat purchases")
                st.caption(
                    self._number(repeats["members_with_repeats"]) + " of "
                    + self._count(repeats["members"], "member") + " bought at "
                    "least one item in more than one basket."
                )
                if len(repeats["items"]) == 0:
                    st.write("Nobody bought the same item twice in these "
                             "baskets.")
                    return
                table = []
                for item in repeats["items"]:
                    table.append({
                        "Item": item["item"],
                        "Members who bought it again": item["members"],
                    })
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "repeat purchases", True)

    def _baskets_tab(self, basket_filter):
        """Show the smallest, largest and average basket, and each size."""
        summary = self._basket_analytics.basket_size_summary(basket_filter)
        boxes = st.columns(3)
        boxes[0].metric("Smallest basket", self._count(summary["smallest"],
                                                       "item"), border=True)
        boxes[1].metric("Largest basket", self._count(summary["largest"],
                                                      "item"), border=True)
        boxes[2].metric("Average basket",
                        str(summary["average"]) + " items", border=True)

        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                table = []
                for row in summary["per_size"]:
                    table.append({
                        "Different items": row["size"],
                        "Baskets": row["baskets"],
                        "% of baskets": self._visualisation_service.share_text(
                            row["share"]
                        ),
                    })
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "basket sizes", True)
            with chart_column:
                self._show_chart(
                    self._visualisation_service.basket_sizes_chart(
                        summary["per_size"]
                    )
                )

    def _activity_tab(self, basket_filter):
        """Show baskets per month or per day with the busiest and
        quietest, or the years side by side."""
        view = st.radio("View by", ["Month", "Day", "Compare years"],
                        horizontal=True, key="activity_view")
        if view == "Compare years":
            self._compare_years(basket_filter)
            return
        if view == "Month":
            period = BasketAnalytics.MONTH
            when = "month"
            quietest_label = "Quietest: "
        else:
            period = BasketAnalytics.DAY
            when = "date"
            # Days with no baskets are not listed, so they cannot be it.
            quietest_label = "Quietest day with baskets: "
        rows = self._basket_analytics.activity(basket_filter, period)

        # The earliest of any equal ones is kept.
        busiest = rows[0]
        quietest = rows[0]
        for row in rows:
            if row["baskets"] > busiest["baskets"]:
                busiest = row
            if row["baskets"] < quietest["baskets"]:
                quietest = row
        if busiest["baskets"] == quietest["baskets"]:
            # Naming one as both busiest and quietest would read oddly.
            st.caption(
                "Every " + view.lower() + " shown has "
                + self._count(busiest["baskets"], "basket") + "."
            )
        else:
            st.caption(
                "Busiest: " + self._when(busiest[when]) + " ("
                + self._count(busiest["baskets"], "basket") + "). "
                + quietest_label + self._when(quietest[when]) + " ("
                + self._count(quietest["baskets"], "basket") + ")."
            )

        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                table = []
                for row in rows:
                    table.append({view: row[when], "Baskets": row["baskets"]})
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "baskets per " + view, True)
            with chart_column:
                self._show_chart(
                    self._visualisation_service.activity_chart(rows, period)
                )
                if period == BasketAnalytics.DAY:
                    st.caption(
                        "Scroll to zoom, drag to move, double-click to reset."
                    )

    def _compare_years(self, basket_filter):
        """Show each month's baskets for every year, side by side."""
        comparison = self._basket_analytics.compare_years(basket_filter)
        years = comparison["years"]
        totals = comparison["totals"]

        if len(years) == 1:
            st.caption(
                "Only " + years[0] + " is in these baskets, so there is "
                "nothing to compare."
            )
        else:
            first = years[0]
            last = years[-1]
            difference = totals[last] - totals[first]
            months_down = 0
            months_compared = 0
            for row in comparison["months"]:
                if row["change"] is not None:
                    months_compared = months_compared + 1
                    if row["change"] < 0:
                        months_down = months_down + 1
            if difference == 0:
                summary = (last + " had the same number of baskets as "
                           + first)
            else:
                more_or_fewer = "more"
                if difference < 0:
                    more_or_fewer = "fewer"
                percent = round(abs(difference) * 100 / totals[first], 1)
                summary = (
                    last + " had " + self._number(abs(difference)) + " "
                    + more_or_fewer + " baskets than " + first + " ("
                    + str(percent) + "% " + more_or_fewer + ")"
                )
            if months_compared > 0 and months_down == months_compared:
                how_many = "all " + self._count(months_compared, "month")
            else:
                how_many = (str(months_down) + " of the "
                            + self._count(months_compared, "month"))
            st.caption(
                summary + ", and fewer in " + how_many + " with a figure "
                "for both years."
            )

        with st.container(border=True):
            table_column, chart_column = st.columns(self.TABLE_AND_CHART)
            with table_column:
                table = []
                for row in comparison["months"]:
                    line = {"Month": row["month"]}
                    for year in years:
                        line[year] = row["baskets"].get(year)
                    line["Change"] = self._visualisation_service.change_text(
                        row["change"]
                    )
                    table.append(line)
                st.dataframe(table, hide_index=True, width="stretch")
                self._download_button(table, "years compared", True)
            with chart_column:
                self._show_chart(
                    self._visualisation_service.compare_years_chart(comparison)
                )

    def _when(self, text):
        """Return a month or date in words, such as "May 2014" or
        "10 January 2015"."""
        if len(text) == 7:
            return datetime.strptime(text, "%Y-%m").strftime("%B %Y")
        day = datetime.strptime(text, self.STORED_DATE)
        # The day of the month without a leading 0, such as "1", not "01".
        return str(day.day) + day.strftime(" %B %Y")

    def _download_button(self, table, name, filtered):
        """Show a Download CSV button that saves table, as on screen.

        name says what the table is; when filtered is True, the filters
        applied are added to the file's name, such as
        "most-purchased-member-2552.csv". Each download is logged.
        """
        file_name = self._file_name(name, filtered) + "." + CsvFormat.extension
        content = self._report_exporter.export({name: table}, CsvFormat())
        if st.download_button(
            "Download CSV", content, file_name=file_name,
            mime=CsvFormat.mime_type, icon=":material/download:",
            key="download_" + file_name,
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

    def _show_chart(self, chart):
        """Show a chart across the width of its column."""
        st.altair_chart(chart, use_container_width=True)

    def _show_clickable_chart(self, chart, field):
        """Show a ranking chart whose bars can be clicked.

        field is "Member" or "Item". A click adds that member or item to
        the filters already set, and the whole page follows. Streamlit
        remembers a chart's last click, so the click is applied once and
        the chart is then given a new key; otherwise the old click would
        come back on the next redraw, even after Clear filters.
        """
        key = ("ranking_" + field + "_"
               + str(st.session_state["click_version"]))
        event = st.altair_chart(chart, use_container_width=True,
                                on_select="rerun", key=key)
        st.caption("Click a bar to filter by it.")

        clicked = event["selection"][VisualisationService.CLICK]
        if len(clicked) == 0:
            return
        current = st.session_state["filter"]
        member_number = current.member_number
        item = current.item
        if field == "Member":
            member_number = int(clicked[0][field])
        else:
            item = clicked[0][field]
        st.session_state["filter"] = Filter(
            member_number=member_number, item=item,
            date_from=current.date_from, date_to=current.date_to,
            month=current.month, year=current.year,
            smallest_basket=current.smallest_basket,
            largest_basket=current.largest_basket,
        )
        st.session_state["click_version"] += 1
        # The Filters bar's fields start again from the new filter, and
        # the Records table starts with no basket selected.
        st.session_state["filters_version"] += 1
        st.session_state["table_version"] += 1
        st.rerun()

    def _count(self, count, word):
        """Return count and word, such as "1 basket" or "8 baskets"."""
        if count == 1:
            return "1 " + word
        return self._number(count) + " " + word + "s"

    def _number(self, value):
        """Return a whole number as text with commas, such as 38,765."""
        return format(value, ",")

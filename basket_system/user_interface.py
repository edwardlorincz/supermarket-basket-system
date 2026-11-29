"""The screen the user sees.

The UserInterface class draws the pages with Streamlit and passes on
what the user clicks. It holds no cleaning, checking or database logic:
it asks the other classes and shows what they return.

So far it has the sidebar and the Dataset page. The other pages are
added one at a time.
"""

import os

import streamlit as st

from basket_system.activity_logger import (
    ActivityLogger,
    ActivityLoggerError,
)
from basket_system.basket_repository import BasketRepositoryError
from basket_system.data_loader import DataLoadError
from basket_system.database_manager import DatabaseManagerError


class UserInterface:
    """Draws the pages and passes the user's actions to the system."""

    SYSTEM_NAME = (
        "Supermarket Basket Data Management and AI-Ready Analytics System"
    )

    # The sidebar: each heading and the pages under it, in order.
    PAGE_GROUPS = [
        ("Insights", ["Overview", "Statistics", "Item links"]),
        ("Data", ["Records", "SQL queries", "Dataset"]),
        ("Output", ["Export"]),
    ]

    # The page shown when the program opens.
    FIRST_PAGE = "Dataset"

    # Streamlit leaves a tall empty strip at the top of the page and of
    # the sidebar, and its theme file has no setting for it. This moves
    # the page title and the system's name up to the top, and moves the
    # arrow that folds the sidebar away, and the arrow that brings it
    # back, to the same bottom left corner, clear of any text.
    # It also turns the boxes that hold a total into grey panels with no
    # outline.
    PAGE_STYLE = """
        <style>
        [data-testid="stMainBlockContainer"] {
            padding-top: 0.5rem !important;
        }
        [data-testid="stHeader"] {
            background: transparent !important;
        }
        [data-testid="stHeader"], [data-testid="stToolbar"] {
            pointer-events: none !important;
        }
        [data-testid="stExpandSidebarButton"] {
            pointer-events: auto !important;
            position: fixed;
            bottom: 0.75rem;
            left: 1.375rem;
        }
        [data-testid="stSidebarContent"] {
            position: relative;
        }
        [data-testid="stSidebarHeader"] {
            height: 0 !important;
            padding: 0 !important;
        }
        [data-testid="stSidebarCollapseButton"] {
            position: absolute;
            bottom: 0.75rem;
            left: 0.75rem;
            z-index: 2;
        }
        [data-testid="stSidebarUserContent"] {
            padding-top: 1.5rem !important;
        }
        [data-testid="stMetric"] {
            background: #1F1F1F !important;
            border-color: transparent !important;
        }
        </style>
    """

    CLEANING_RULES = [
        "Bad rows are left out and listed with their line number.",
        "Item names are trimmed and put in small letters.",
        "Repeated rows are counted as quantity, not thrown away.",
        "Dates are stored year first, so they sort in order.",
    ]

    def __init__(self, settings, data_loader, data_cleaner,
                 basket_repository, activity_logger):
        """Remember the objects the pages ask."""
        self._settings = settings
        self._data_loader = data_loader
        self._data_cleaner = data_cleaner
        self._basket_repository = basket_repository
        self._activity_logger = activity_logger

    @staticmethod
    def show_start_up_error(message):
        """Show why the system could not start, and nothing else."""
        st.set_page_config(page_title=UserInterface.SYSTEM_NAME)
        st.title("The system could not start")
        st.error(message)

    def run(self):
        """Draw the sidebar and the page the user is on."""
        st.set_page_config(page_title=self.SYSTEM_NAME, layout="wide")
        st.html(self.PAGE_STYLE)

        if "cleaning_report" not in st.session_state:
            self._start_up()

        pages = self._make_pages()
        current_page = st.navigation(
            list(pages.values()), position="hidden"
        )
        self._draw_sidebar(pages)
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

    # The sidebar

    def _make_pages(self):
        """Return one Streamlit page for each page in PAGE_GROUPS."""
        builders = {"Dataset": self._dataset_page}

        pages = {}
        for heading, titles in self.PAGE_GROUPS:
            for title in titles:
                if title in builders:
                    builder = builders[title]
                else:
                    builder = self._page_not_built_yet
                pages[title] = st.Page(
                    builder,
                    title=title,
                    url_path=title.lower().replace(" ", "-"),
                    default=(title == self.FIRST_PAGE),
                )
        return pages

    def _draw_sidebar(self, pages):
        """Draw the system's name and the grouped list of pages."""
        with st.sidebar:
            st.markdown("**" + self.SYSTEM_NAME + "**")
            for heading, titles in self.PAGE_GROUPS:
                st.caption(heading)
                for title in titles:
                    st.page_link(pages[title], label=title)

    def _page_not_built_yet(self):
        """Stand in for a page that is built in a later step."""
        st.info("This page is built in a later step.")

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
            st.title("Dataset", width="content")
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
        self._show_totals(report)
        self._show_names_tidied(report)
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
        return "Last loaded: " + when.strftime("%d %B %Y, %H:%M")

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
        columns[3].metric("Records kept", kept, border=True)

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
        """Warn what a reset does; reset only if Confirm is pressed."""
        st.write(
            "This resets the database to the dataset file. Baskets you "
            "have added or changed will be lost."
        )
        confirm_column, cancel_column = st.columns(2)
        if confirm_column.button("Confirm", type="primary", width="stretch"):
            self._reset_to_dataset_file()
            st.rerun()
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    def _number(self, value):
        """Return a whole number as text with commas, such as 38,765."""
        return format(value, ",")

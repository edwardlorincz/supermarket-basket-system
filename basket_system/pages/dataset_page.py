"""The Dataset page, and loading the dataset file.

DatasetPage shows what cleaning the file found and offers to reset the
database to the file. It also does the loading itself, which UserInterface
asks for once when the program opens (start_up). A different file can be
loaded once from the page; it replaces the baskets, but the dataset file
in settings.ini stays the program's dataset, and a reset goes back to it
(build log entry 210).
"""

import os
import tempfile

import streamlit as st

from basket_system.activity_logger import ActivityLogger, ActivityLoggerError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.data_loader import DataLoader, DataLoadError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page


class DatasetPage(Page):
    """Loads the dataset file and shows its cleaning report."""

    def __init__(self, activity_logger, report_exporter, settings, data_loader,
                 data_cleaner, basket_repository):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._settings = settings
        self._data_loader = data_loader
        self._data_cleaner = data_cleaner
        self._basket_repository = basket_repository

    TITLE = "Dataset"

    CLEANING_RULES = [
        "Bad rows are left out and listed with their line number.",
        "Item names are trimmed and put in small letters.",
        "Repeated rows are counted as quantity, not thrown away: the "
        "file has no quantity column, so the same item twice in a "
        "basket is read as bought twice, and no row is lost.",
        "Dates are stored year first, so they sort in order.",
    ]

    # How many basket codes of each kind the reset pop-up lists.
    CODES_LISTED = 20

    # Ends the log line of a load from an uploaded file, so the page
    # can tell such a load from one of the dataset file.
    UPLOADED_MARK = " (uploaded)"

    def start_up(self):
        """Work out the cleaning report when the program opens.

        On the first start, the cleaned records are stored as well. The
        first start is a database with no baskets and no members: a new
        database file. A database the user has emptied by deleting
        baskets keeps its members (delete_basket leaves them), so it is
        left empty. A database that holds baskets is never changed here.

        On a first start, a file that has rows, none of which could be
        used, is reported as a problem and logged as a failed load. The
        usual cause is a wrong setting, such as the date format, and
        opening on an empty program without a word would hide it. When
        the database already holds baskets it is left alone, and the
        cleaning report on this page shows the rows left out.
        """
        st.session_state["cleaning_report"] = None
        st.session_state["problem"] = None
        first_start = False
        try:
            first_start = (self._basket_repository.count_baskets() == 0
                           and self._basket_repository.count_members() == 0)
            records = self._clean_dataset_file()
            if first_start:
                if len(records) == 0 and self._data_loader.rows_read > 0:
                    problem = self._nothing_usable()
                    st.session_state["problem"] = problem
                    self._log_once(ActivityLogger.LOAD_FAILED, problem)
                else:
                    self._basket_repository.replace_all_baskets(records)
                    # A load that stored baskets is always logged; only
                    # a load that left the database empty can repeat.
                    log = self._log
                    if len(records) == 0:
                        log = self._log_once
                    log(ActivityLogger.DATASET_LOADED,
                        self._load_detail(records))
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.session_state["problem"] = str(error)
            if first_start:
                self._log_once(ActivityLogger.LOAD_FAILED, str(error))

    def _log_once(self, action, detail):
        """Log a first-start load that left the database empty, unless
        the newest load in the log is already the same one.

        A database left empty (a dataset file with no usable row, or a
        reset to one) looks like a first start in every new session;
        without this each would add the same line again. A load that
        stores baskets is logged with _log every time, even if its line
        matches the last one (a new database file loaded again).
        """
        try:
            loads = self._activity_logger.entries(
                ActivityLogger.KINDS["Loads and resets"])
        except ActivityLoggerError:
            loads = []
        if (len(loads) > 0 and loads[0]["action"] == action
                and loads[0]["detail"] == " ".join(detail.split())):
            return
        self._log(action, detail)

    def _reset_to_dataset_file(self):
        """Replace everything in the database with the dataset file."""
        st.session_state["problem"] = None
        try:
            records = self._clean_dataset_file()
            self._basket_repository.replace_all_baskets(records)
            self._log(
                ActivityLogger.DATABASE_RESET, self._load_detail(records)
            )
            # The reset happened, but it left nothing: say why.
            if len(records) == 0 and self._data_loader.rows_read > 0:
                st.session_state["problem"] = self._nothing_usable()
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.session_state["problem"] = str(error)
            self._log(ActivityLogger.LOAD_FAILED, str(error))

    def _nothing_usable(self):
        """Return the message for a dataset file that has rows, none of
        which could be used."""
        file_name = os.path.basename(self._settings.dataset_path)
        return (
            "No row of " + file_name + " could be used ("
            + self._count(self._data_loader.rows_read, "row")
            + " read), so no baskets were loaded. If every date was "
            "refused, check date_format in settings.ini."
        )

    def _load_detail(self, records):
        """Return the log detail for a load: how many basket lines, and
        which file."""
        file_name = os.path.basename(self._settings.dataset_path)
        return (self._number(len(records)) + " basket lines from "
                + file_name)

    def _clean_dataset_file(self):
        """Read and clean the dataset file and keep the cleaning report.

        Returns the cleaned records. The database is not touched.
        """
        file_name = os.path.basename(self._settings.dataset_path)
        records, report = self._clean_file(self._data_loader, file_name)
        st.session_state["cleaning_report"] = report
        return records

    def _clean_file(self, data_loader, file_name):
        """Read and clean a file through data_loader.

        Returns (records, report): the cleaned records, and the cleaning
        report the page shows, with the file's name. The dataset file
        and a file loaded from the page both go through here, so both
        are checked in exactly the same way. The database is not
        touched.
        """
        rows = data_loader.load()
        records = self._data_cleaner.clean(rows)

        # One list of every row that was not used: those the loader
        # could not read and those the cleaner rejected, in file order.
        lines_and_reasons = []
        for line, reason in data_loader.skipped:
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

        report = {
            "file": file_name,
            "rows_in_file": data_loader.rows_read,
            "rows_left_out": rows_left_out,
            "repeats_merged": self._data_cleaner.repeats_merged,
            "records_kept": self._data_cleaner.records_produced,
            "names_tidied": names_tidied,
        }
        return records, report

    def _check_upload(self, file_name, content):
        """Read and clean a file loaded from the page.

        content is the file's bytes. They are written to a temporary
        file for DataLoader, which reads files by name, and the
        temporary file is removed straight away. Returns (records,
        report), as _clean_file does. Raises DataLoadError if the file
        cannot be used at all.
        """
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "upload.csv")
            with open(path, "wb") as file:
                file.write(content)
            try:
                return self._clean_file(DataLoader(path), file_name)
            except DataLoadError as error:
                # Name the user's file, not the temporary copy.
                raise DataLoadError(str(error).replace(path, file_name))

    def draw(self):
        """Show what cleaning the dataset file found, the Reset button,
        and the way to load a different file."""
        file_name = os.path.basename(self._settings.dataset_path)
        report = st.session_state["cleaning_report"]
        # After a file is loaded from the page, the report is that file's.
        if report is not None:
            file_name = report["file"]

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
        st.caption(self._plain(file_name) + " · " + self._last_loaded())

        if st.session_state["problem"] is not None:
            st.error(self._plain(st.session_state["problem"]))
        self._say_if_an_upload_is_loaded(report)

        if report is None:
            st.info(
                "The cleaning report cannot be shown because the dataset "
                "file could not be read. Baskets already in the database "
                "are not affected."
            )
            self._load_a_different_file()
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
        self._load_a_different_file()

    def _load_a_different_file(self):
        """Offer to load a different CSV file once, in place of the
        baskets in the database."""
        with st.container(border=True):
            st.subheader("Load a different file")
            st.write(
                "A CSV file with the same three columns (Member_number, "
                "Date, itemDescription) is cleaned in the same way and, "
                "if you confirm, replaces every basket in the database. "
                "The file is not kept: Reset to dataset file goes back "
                "to " + os.path.basename(self._settings.dataset_path)
                + "."
            )
            upload = st.file_uploader("CSV file", type=["csv"],
                                      key="dataset_upload")
            if upload is not None and st.button(
                "Load this file", icon=":material/upload:"
            ):
                ask = st.dialog("Load a different file")(
                    self._upload_pop_up)
                ask(upload.name, upload.getvalue())

    def _upload_pop_up(self, file_name, content):
        """Say what loading the file will do; load it only on Confirm."""
        try:
            records, report = self._check_upload(file_name, content)
            differences = self._basket_repository.differences_from(records)
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            st.write("The file cannot be loaded, so nothing will change.")
            if st.button("Close", width="stretch"):
                st.rerun()
            return
        shown_name = self._plain(file_name)
        if len(records) == 0:
            st.error(
                "No row of " + shown_name + " could be used ("
                + self._count(report["rows_in_file"], "row") + " read)."
            )
            st.write("The file cannot be loaded, so nothing will change.")
            if st.button("Close", width="stretch"):
                st.rerun()
            return

        st.write(
            shown_name + ": " + self._count(report["rows_in_file"], "row")
            + " read, " + self._number(len(report["rows_left_out"]))
            + " left out, "
            + self._count(report["repeats_merged"], "repeat") + " merged, "
            + self._count(report["records_kept"], "basket line") + " kept."
        )
        st.write("Loading it replaces every basket in the database.")
        if (len(differences["to_remove"]) + len(differences["to_replace"])
                + len(differences["to_add"]) == 0):
            st.write("The database already matches this file. Loading it "
                     "will change nothing.")
        self._show_codes(
            differences["to_remove"], "in the database but not in the file",
            "will be removed",
        )
        self._show_codes(
            differences["to_replace"], "different from the file",
            "will be replaced with the file's version",
        )
        self._show_codes(
            differences["to_add"], "in the file but not in the database",
            "will be added",
        )
        confirm_column, cancel_column = st.columns(2)
        if confirm_column.button("Confirm", type="primary", width="stretch"):
            self._load_upload(records, report)
            st.session_state["table_version"] += 1
            st.rerun()
        if cancel_column.button("Cancel", width="stretch"):
            st.rerun()

    def _load_upload(self, records, report):
        """Replace the baskets with a checked file's records and log it.

        The page's cleaning report then describes that file.
        """
        st.session_state["problem"] = None
        try:
            self._basket_repository.replace_all_baskets(records)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.session_state["problem"] = str(error)
            self._log(ActivityLogger.LOAD_FAILED, str(error))
            return
        # Marked, so a file with the same name as the dataset file can
        # still be told apart from it.
        report["uploaded"] = True
        st.session_state["cleaning_report"] = report
        self._log(ActivityLogger.DATASET_LOADED,
                  self._number(len(records)) + " basket lines from "
                  + report["file"] + self.UPLOADED_MARK)

    def _say_if_an_upload_is_loaded(self, report):
        """Say so when the baskets came from an uploaded file but the
        report shown is the dataset file's, as it is in a new session
        after an upload."""
        try:
            loads = self._activity_logger.entries(
                [ActivityLogger.DATASET_LOADED, ActivityLogger.DATABASE_RESET])
        except ActivityLoggerError:
            return
        if len(loads) == 0:
            return
        detail = loads[0]["detail"]
        if not detail.endswith(self.UPLOADED_MARK):
            return
        # The detail is "N basket lines from name.csv (uploaded)".
        name = detail[:-len(self.UPLOADED_MARK)].split(" from ", 1)[-1]
        # The log keeps one space where the name had several. The report
        # shown must be the uploaded one, not a dataset file with the
        # same name.
        if (report is not None and report.get("uploaded")
                and " ".join(report["file"].split()) == name):
            return
        said = ("The baskets in the database came from an uploaded "
                "file, " + self._plain(name) + ", loaded "
                + self._shown_time(loads[0]["when"]) + ".")
        if report is not None:
            said = (said + " The report below is for the dataset file; "
                    "Reset to dataset file loads it again.")
        st.info(said)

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
        st.subheader("What cleaning the file found")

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
            + " left out = "
            + self._count(report["rows_in_file"], "row")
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
            # Only read here: the page's report changes on Confirm, so
            # Cancel leaves it describing what is in the database.
            records = self._clean_file(
                self._data_loader,
                os.path.basename(self._settings.dataset_path))[0]
            differences = self._basket_repository.differences_from(records)
        except (DataLoadError, BasketRepositoryError,
                DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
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

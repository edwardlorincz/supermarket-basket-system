"""The Export page: the full report as one Excel file, one section as a
CSV file, or the baskets in the two shapes AI tools read.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLogger
from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page
from basket_system.report_exporter import CsvFormat, ExcelFormat


class ExportPage(Page):
    """Offers the full report and its sections as downloads."""

    def __init__(self, activity_logger, report_exporter):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)

    TITLE = "Export"

    # The name of the full report's file.
    REPORT_FILE = "basket-report"

    # The two files for AI tools: (button, file name, what it suits).
    AI_FILES = [
        ("Baskets as lists", "baskets-for-ai-list",
         "One row per basket, its items joined by a semicolon: the shape "
         "association rule mining reads, such as the Apriori algorithm."),
        ("Baskets as a table", "baskets-for-ai-table",
         "One row per basket and one column per item, 1 if the basket "
         "holds it and 0 if not: the shape machine-learning libraries "
         "read."),
    ]

    def draw(self):
        """Offer the full report as Excel, one section as CSV, and every
        basket in the two shapes AI tools read."""
        st.title(self._page_title("Export"))
        st.badge("Every basket", icon=":material/select_all:")
        st.caption(
            "The filters on Records, Statistics and Item links do not apply "
            "here."
        )
        try:
            sections = self._report_exporter.report_sections()
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(self._plain(str(error)))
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

        self._data_for_ai_tools()

    def _data_for_ai_tools(self):
        """Offer every basket in the two shapes AI tools read."""
        try:
            tables = [self._report_exporter.basket_list(),
                      self._report_exporter.basket_table()]
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        with st.container(border=True):
            st.subheader("Data for AI tools")
            st.write(
                "Every basket, ready for the tools the report suggests "
                "for future work."
            )
            columns = st.columns(2)
            for number in range(len(self.AI_FILES)):
                label, name, use = self.AI_FILES[number]
                file_name = name + "." + CsvFormat.extension
                with columns[number]:
                    st.caption(use)
                    if st.download_button(
                        label + " (CSV)",
                        self._report_exporter.export(
                            {name: tables[number]}, CsvFormat()),
                        file_name=file_name, mime=CsvFormat.mime_type,
                        icon=":material/download:", key="download_" + name,
                    ):
                        self._log(ActivityLogger.EXPORTED, file_name)

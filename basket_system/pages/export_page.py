"""The Export page: the full report as one Excel file, or one section as
a CSV file.
"""

import streamlit as st

from basket_system.activity_logger import ActivityLogger
from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page
from basket_system.report_exporter import ExcelFormat


class ExportPage(Page):
    """Offers the full report and its sections as downloads."""

    def __init__(self, activity_logger, report_exporter):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)

    TITLE = "Export"

    # The name of the full report's file.
    REPORT_FILE = "basket-report"

    def draw(self):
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

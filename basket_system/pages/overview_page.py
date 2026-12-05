"""The Overview page: the five totals, the key findings and two charts,
from every basket.
"""

import streamlit as st

from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.filter import Filter
from basket_system.pages.page import Page


class OverviewPage(Page):
    """The first page: the headline numbers."""

    def __init__(self, activity_logger, report_exporter, basket_analytics,
                 algorithm_service, visualisation_service):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._basket_analytics = basket_analytics
        self._algorithm_service = algorithm_service
        self._visualisation_service = visualisation_service

    TITLE = "Overview"

    # How many items the Overview's chart of most purchased items shows.
    OVERVIEW_ITEMS = 10

    # The (?) hints on the two counts of records.
    RECORDS_HINT = ("Every item bought, counting a repeat in the same "
                    "basket again. Matches the rows in the dataset file.")

    BASKET_LINES_HINT = ("One line per item in a basket. A repeated item "
                         "is one line with a quantity.")

    def draw(self):
        """Show the five totals, the key findings and two charts, from
        the whole dataset."""
        st.title(self._page_title("Overview"))
        if st.session_state["problem"] is not None:
            st.warning(self._plain(self._sentence(
                st.session_state["problem"])) + " The Dataset page has "
                "the details.")
        if st.session_state["log_problem"] is not None:
            st.warning(self._plain(self._sentence(
                st.session_state["log_problem"])) + " The Activity log "
                "page has the details.")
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
            st.error(self._plain(str(error)))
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

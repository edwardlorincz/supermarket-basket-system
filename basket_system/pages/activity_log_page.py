"""The Activity log page: every line of the log, newest first, by kind.
"""

import os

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

    def draw(self):
        """Show every line of the activity log, newest first: a count of
        each kind of action, and a list to show one kind."""
        st.title(self._page_title("Activity log"))
        st.caption(
            "Every change, download, query, load and reset, newest first, "
            "from " + os.path.basename(self._settings.log_path) + "."
        )
        # A line the log could not take earlier in this visit.
        if st.session_state["log_problem"] is not None:
            st.warning(self._plain(self._sentence(
                st.session_state["log_problem"])) + " Something done or "
                "tried in this visit has no line in the log below.")
        kinds = list(ActivityLogger.KINDS)
        try:
            everything = self._activity_logger.entries()
            counts = []
            for kind in kinds:
                counts.append(len(self._activity_logger.entries(
                    ActivityLogger.KINDS[kind]
                )))
        except ActivityLoggerError as error:
            st.error(self._plain(str(error)))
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
                         height=self._table_height(len(table)))
            st.caption(self._count(len(shown), "line"))
            self._download_button(download, name, False)

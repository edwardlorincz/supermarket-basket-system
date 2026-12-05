"""The Statistics page: four tabs of statistics (Items, Members, Baskets,
Activity), all following the Filters bar.
"""

from datetime import datetime

import streamlit as st

from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_analytics import (
    BasketAnalytics,
    BasketAnalyticsError,
)
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.filter import Filter
from basket_system.pages.page import Page
from basket_system.visualisation_service import VisualisationService


class StatisticsPage(Page):
    """Shows the statistics for the filtered baskets."""

    def __init__(self, activity_logger, report_exporter, settings,
                 basket_analytics, algorithm_service, visualisation_service,
                 filters_bar):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._settings = settings
        self._basket_analytics = basket_analytics
        self._algorithm_service = algorithm_service
        self._visualisation_service = visualisation_service
        self._filters = filters_bar

    TITLE = "Statistics"

    # How many levels of the search tree "How the ranking works" lists.
    TREE_LEVELS_SHOWN = 5

    def draw(self):
        """Show the four Statistics tabs for the baskets that pass the
        filters. The filters are the same ones the Records page uses."""
        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("Statistics"), width="content")
            self._filters.button()
        self._filters.chips()
        try:
            basket_filter = st.session_state["filter"]
            totals = self._basket_analytics.filter_totals(basket_filter)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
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
                    st.error(self._plain(str(error)))

    def _items_tab(self, basket_filter):
        """Show the most and least purchased items, from the search tree."""
        boxes = st.columns(3)
        rows = boxes[0].number_input(
            "Rows to show", min_value=1, max_value=20,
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
            name = self._plain(basket_filter.item)
            st.caption(
                "Only baskets containing " + name + " are counted, so "
                + name + " is in 100% of them."
            )
        if in_range == 0:
            st.info("No items are in this range.")
            return
        if in_range <= rows:
            st.caption(
                "Only " + self._count(in_range, "item") + " to show, so "
                "both lists hold the same items."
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
            + " in " + self._count(result["height"], "level") + ", and "
            "the fewest possible is " + str(result["best_height"]) + ". "
            "The counts are sorted and the middle one is added first, "
            "then the middle of each half, so every node has about as "
            "many counts on its left as on its right. If the counts had "
            "been added smallest first, the tree would have "
            + self._count(result["worst_height"], "level")
            + ", one per count, and would work like a list."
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
            "Rows to show", min_value=1, max_value=20,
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
                baskets = "baskets"
                if abs(difference) == 1:
                    baskets = "basket"
                summary = (
                    last + " had " + self._number(abs(difference)) + " "
                    + more_or_fewer + " " + baskets + " than " + first
                    + " ("
                    + self._basket_analytics.percent_change_text(
                        totals[first], totals[last]) + ")"
                )
            if months_compared == 1 and months_down == 1:
                how_many = "the one month"
            elif months_compared > 0 and months_down == months_compared:
                how_many = "all " + self._count(months_compared, "month")
            else:
                how_many = (str(months_down) + " of the "
                            + self._count(months_compared, "month"))
            if months_compared == 0:
                # No month has a figure for both years: nothing to add.
                st.caption(summary + ".")
            else:
                st.caption(
                    summary + ", and fewer in " + how_many + " with a "
                    "figure for both years."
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
                # In the file a month with no baskets in a year is left
                # empty. (A missing number would turn the whole column
                # into decimals, 1.0 for 1.)
                download = []
                for line in table:
                    filled = {}
                    for heading in line:
                        filled[heading] = line[heading]
                        if filled[heading] is None:
                            filled[heading] = ""
                    download.append(filled)
                self._download_button(download, "years compared", True)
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

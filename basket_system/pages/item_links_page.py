"""The Item links page: what customers who bought an item also bought,
the related items found by the breadth-first search, the most common
item combinations, and the items with the most strong links. The graph
is built from the baskets that pass the filters shared with Records and
Statistics (build log entry 209).
"""

import streamlit as st

from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.pages.page import Page


class ItemLinksPage(Page):
    """Shows the links between items, from the item graph."""

    def __init__(self, activity_logger, report_exporter, settings,
                 algorithm_service, visualisation_service, filters_bar):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._settings = settings
        self._algorithm_service = algorithm_service
        self._visualisation_service = visualisation_service
        self._filters = filters_bar

    TITLE = "Item links"

    # The item the page starts on: the best-seller everyone knows.
    FIRST_ITEM = "whole milk"

    def draw(self):
        """Show which items go with the chosen item, from the item graph
        of the baskets that pass the filters."""
        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("Item links"), width="content")
            self._filters.button()
        self._filters.chips()
        basket_filter = st.session_state["filter"]
        try:
            items = []
            for row in self._algorithm_service.all_items(basket_filter):
                items.append(row["item"])
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        if len(items) == 0:
            if basket_filter.is_empty():
                st.info("There are no baskets in the database.")
            else:
                st.info("No baskets pass these filters.")
            return
        items = sorted(items)

        # A row clicked in the Related items or Most connected items
        # table moves the page to that item.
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
        # The item to show, in this order: the picker's own choice; if
        # Streamlit has forgotten it, the item last shown, kept under a
        # key of its own ("links_chosen"); otherwise whole milk.
        # Streamlit forgets a picker's choice when the page starts over
        # before the picker is drawn (as pressing Apply in the Filters
        # bar does), and treats a picker whose list has changed as a new
        # one; giving it the choice before it is drawn survives both.
        # An item the filters have just left out cannot stay chosen.
        chosen = st.session_state.get("links_item")
        if chosen not in items:
            chosen = st.session_state.get("links_chosen")
        if chosen not in items:
            chosen = items[start]
        st.session_state["links_item"] = chosen

        boxes = st.columns(3)
        item = boxes[0].selectbox("Item", items, key="links_item")
        st.session_state["links_chosen"] = item
        rows = boxes[1].number_input(
            "Rows to show", min_value=1, max_value=20,
            value=self._settings.starting_rows, step=1, key="links_rows",
        )
        try:
            links = self._algorithm_service.item_links(item, rows,
                                                       basket_filter)
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(self._plain(str(error)))
            return

        facts = links["facts"]
        st.caption("Linking the items in "
                   + self._count(facts["baskets"], "basket") + ".")
        if facts["trusted_pairs"] == 0:
            where = "pass these filters"
            if basket_filter.is_empty():
                where = "are in the database"
            st.info(
                "Too few baskets " + where + " for any trusted link: a "
                "pair must share at least "
                + str(self._settings.link_minimum) + " baskets."
            )
            return

        with st.container(border=True):
            self._also_bought(item, links["also_bought"])
        with st.container(border=True):
            self._related_items(item, links["related"])
        with st.container(border=True):
            self._combinations(links["combinations"])
        with st.container(border=True):
            self._most_connected(links["most_connected"])
        with st.expander("How the item graph works"):
            self._how_the_graph_works(item, links["facts"])

    def _also_bought(self, item, also_bought):
        """Show what customers who bought item also bought, by lift."""
        name = self._plain(item)
        st.subheader("Customers who bought " + name + " also bought")
        minimum = str(self._settings.link_minimum)
        if len(also_bought) == 0:
            st.write(
                self._plain(item[0].upper() + item[1:])
                + " is not bought with any item "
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
        st.dataframe(table, hide_index=True, width="stretch")
        self._download_button(table, "also bought with " + item, True)
        st.caption(
            "Lift above 1: bought together more often than chance. "
            "Confidence: the share of " + name + "'s baskets that also "
            "hold the item. Only items bought together in " + minimum
            + " or more baskets."
        )

    def _related_items(self, item, related):
        """Show the breadth-first search from item: a table beside the
        rings chart. Clicking a row moves the page to that item."""
        name = self._plain(item)
        st.subheader("Related items")
        if len(related) == 0:
            st.write(
                "No item is strongly linked to " + name + " (a lift of "
                "at least " + str(self._settings.strong_lift) + " from "
                + str(self._settings.link_minimum) + " or more baskets)."
            )
            return
        st.caption(
            "Found by breadth-first search over strong links, up to "
            + self._count(self._settings.related_steps, "step") + ": step "
            "1 is strongly linked to " + name + ", and each later step to "
            "an item of the step before."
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
            self._download_button(table, "related to " + item, True)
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
        st.subheader("Common item combinations")
        table = []
        for row in combinations:
            table.append({
                "Pair": row["first"] + " + " + row["second"],
                "Baskets together": row["together"],
                "% of baskets": self._visualisation_service.share_text(
                    row["share"]
                ),
                "Lift": row["lift"],
            })
        with st.columns(self.TABLE_AND_CHART)[0]:
            st.dataframe(table, hide_index=True, width="stretch")
            self._download_button(table, "common combinations", True)
        st.caption(
            "The most common pairs are mostly best-sellers bought "
            "together by chance: a lift below 1 means less often than "
            "chance."
        )

    def _most_connected(self, most_connected):
        """Show the items with the most strong links, the hubs of the
        graph. Clicking a row moves the page to that item."""
        st.subheader("Most connected items")
        if len(most_connected) == 0:
            st.write("No item has a strong link.")
            return
        table = []
        for row in most_connected:
            table.append({
                "Item": row["item"],
                "Strong links": row["strong_links"],
                "Linked to at all": row["links"],
                "Baskets": row["baskets"],
            })
        # Across the page: four columns do not fit in half of it.
        key = "connected_" + str(st.session_state["related_version"])
        event = st.dataframe(table, hide_index=True, width="stretch",
                             on_select="rerun", selection_mode="single-row",
                             key=key)
        st.caption("Click an item in the table to move to it.")
        self._download_button(table, "most connected items", True)
        st.caption(
            "Counted over strong links only (a lift of at least "
            + str(self._settings.strong_lift) + " from "
            + str(self._settings.link_minimum) + " or more baskets). "
            "Counted over every link, the best-sellers would simply come "
            "first, because they share a basket with almost everything."
        )
        chosen = event["selection"]["rows"]
        if len(chosen) == 0:
            return
        # The same way as the Related items table: applied once, then
        # both tables get a new key.
        st.session_state["links_next_item"] = (
            most_connected[chosen[0]]["item"]
        )
        st.session_state["related_version"] += 1
        st.rerun()

    def _how_the_graph_works(self, item, facts):
        """Explain the item graph and the search, with live figures."""
        st.write(
            "Every item is a point (a node) in a graph, and every pair of "
            "items bought in the same basket is joined by a link (an "
            "edge). A link's weight is the number of baskets that hold "
            "both items. The graph is kept as an adjacency list: a "
            "dictionary giving each item its linked items and weights."
        )
        name = self._plain(item)
        are = " are strong "
        if facts["strong_links"] == 1:
            are = " is strong "
        st.write(
            "This graph holds " + self._count(facts["items"], "item")
            + " joined by " + self._count(facts["pairs"], "pair") + ". "
            + self._count(facts["strong_links"], "link") + are
            + "(a lift of at least " + str(self._settings.strong_lift)
            + " from " + str(self._settings.link_minimum) + " or more "
            "baskets). " + self._plain(item[0].upper() + item[1:])
            + " is bought with "
            + self._count(facts["degree"], "different item") + "."
        )
        st.write(
            "Related items are found by breadth-first search: start at "
            "the chosen item, visit every strong link (step 1), then the "
            "strong links of those items (step 2), and so on up to "
            + self._count(self._settings.related_steps, "step") + ", "
            "using a queue so items are visited one step at a time and a "
            "record so none is visited twice. The strongest links are "
            "visited first."
        )
        st.write(
            "Building the graph takes about k x k steps for a basket of "
            "k items (most baskets have 2), and the search looks at each "
            "item and link at most once: O(items + links)."
        )

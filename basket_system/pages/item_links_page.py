"""The Item links page: how items go together, from the item graph of
the baskets that pass the filters shared with Records and Statistics
(build log entry 209).

Redesigned in build log entry 259 from the agreed mockup (build note
18). The page opens on an overview of every item, laid out like the
Statistics page: Most connected (the items with the most strong links)
and Common pairs (every trusted pair). Clicking a bar describes it in
the side panel, and a green "See links for ..." button opens that item;
the search box opens any item at once. An item's view shows what its
buyers also bought and the related items found by the breadth-first
search, with "All items" to go back.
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

    # Where the page keeps the bar chosen on each chart (see
    # ScreenPart._chosen).
    STORE = "links"

    # The most rows Also bought shows (InputValidator's limit).
    MOST_ALSO_BOUGHT = 20

    def draw(self):
        """Show the overview of every item, or the links of the item
        chosen, from the item graph of the baskets that pass the
        filters."""
        with st.container(horizontal=True,
                          horizontal_alignment="distribute",
                          vertical_alignment="center"):
            st.title(self._page_title("Item links"), width="content")
            self._filters.button()
        self._filters.chips()
        basket_filter = st.session_state["filter"]
        try:
            items = self._algorithm_service.all_items(basket_filter)
            if len(items) == 0:
                if basket_filter.is_empty():
                    st.info("There are no baskets in the database.")
                else:
                    st.info("No baskets pass these filters.")
                return
            overview = self._algorithm_service.links_overview(basket_filter)
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.error(self._plain(str(error)))
            return

        facts = overview["facts"]
        st.caption(
            "Linking the items in " + self._count(facts["baskets"], "basket")
            + ": " + self._count(facts["items"], "item") + ", "
            + self._count(facts["trusted_pairs"], "trusted pair") + ", "
            + self._count(facts["strong_links"], "strong link") + "."
        )
        if facts["trusted_pairs"] == 0:
            where = "pass these filters"
            if basket_filter.is_empty():
                where = "are in the database"
            st.info(
                "Too few baskets " + where + " for any trusted link: a "
                "pair must share at least "
                + str(self._settings.link_minimum) + " baskets."
            )
            self._search(items)
            return

        # An item the filters have just left out cannot stay open: the
        # page goes back to the overview.
        names = [row["item"] for row in items]
        if st.session_state["links_shown"] not in names:
            st.session_state["links_shown"] = None
        if st.session_state["links_shown"] is None:
            self._overview(overview, items)
        else:
            self._item_view(st.session_state["links_shown"], items,
                            basket_filter, overview)
        self._how_the_graph_works(facts)

    # Moving between the overview and an item

    def _search(self, items):
        """Show the search box that opens any item: every item, most
        bought first, with its baskets; typing narrows the list."""
        counts = {}
        for row in items:
            counts[row["item"]] = row["baskets"]
        st.selectbox(
            "Go to an item", [row["item"] for row in items], index=None,
            placeholder="Go to an item: search " + self._number(len(items)),
            format_func=lambda name: (name + " · "
                                      + self._number(counts[name])
                                      + " baskets"),
            key="links_search", on_change=self._searched,
            label_visibility="collapsed", width=360)

    def _searched(self):
        """Open the item picked in the search box (its callback)."""
        picked = st.session_state["links_search"]
        if picked is not None:
            self._open(picked)
        st.session_state["links_search"] = None

    def _open(self, item):
        """Show item's links, with nothing chosen on its charts."""
        st.session_state["links_shown"] = item
        st.session_state["links_chosen"].clear()

    def _back(self):
        """Go back to the overview (the All items button's callback)."""
        st.session_state["links_shown"] = None
        st.session_state["links_chosen"].clear()

    # The overview

    def _overview(self, overview, items):
        """Show Most connected and Common pairs, each with its chart,
        side panel and table, and the search box above them."""
        # The search box sits on the tabs' line, at the right (the
        # mockup); the page's style places it there.
        with st.container(key="bi-links-search"):
            self._search(items)
        tabs = st.tabs(["Most connected", "Common pairs"])
        with tabs[0]:
            self._most_connected(overview)
        with tabs[1]:
            self._common_pairs(overview)

    def _most_connected(self, overview):
        """Every item by its strong links (build note 18)."""
        connected = overview["connected"]
        with st.container(border=True, key="bi-box-links-connected"):
            controls = self._box_head("links-connected", "Most connected",
                                      "Items with the most strong links")
            with controls[0]:
                rows = self._rows_control(
                    "links_connected_rows", len(connected),
                    self._settings.starting_rows)
            shown = connected[:rows]
            table = []
            chart_rows = []
            for row in shown:
                table.append({"Item": row["item"],
                              "Strong links": row["strong_links"],
                              "Bought with": row["links"],
                              "Baskets": row["baskets"]})
                chart_rows.append({"Label": row["item"],
                                   "Strong links": row["strong_links"],
                                   "Baskets": row["baskets"]})
            with controls[1]:
                self._download_button(table, "most connected items", True,
                                      "CSV")
            chosen = self._chosen("connected", [row["item"] for row in shown],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Strong links", chosen), "connected",
                    self.STORE)
            with side_column:
                if chosen is None:
                    none = 0
                    for row in connected:
                        if row["strong_links"] == 0:
                            none = none + 1
                    st.html(self._panel(
                        "Strong links",
                        self._number(overview["facts"]["strong_links"]),
                        "pairs bought together well above chance", [
                            ("Most strong links", self._name(
                                connected[0]["item"]) + " · "
                             + str(connected[0]["strong_links"])),
                            ("Items with none", self._number(none) + " of "
                             + self._number(len(connected)))],
                        ["A strong link is a pair bought together at least "
                         + str(self._settings.strong_lift) + " times as "
                         "often as chance (lift), in "
                         + str(self._settings.link_minimum)
                         + " or more baskets."],
                        "Click a bar to see that item."))
                else:
                    place = [row["item"] for row in connected].index(chosen)
                    row = connected[place]
                    strongest = []
                    for link in row["strongest"]:
                        strongest.append((self._name(link["item"]),
                                          "lift " + str(link["lift"])))
                    notes = []
                    if len(strongest) == 0:
                        notes = ["No strong links: nothing is bought with "
                                 "it well above chance in "
                                 + str(self._settings.link_minimum)
                                 + " or more baskets."]
                    self._side_with_buttons("connected", self._panel(
                        self._name(chosen), str(row["strong_links"]),
                        self._word(row["strong_links"], "strong link"), [
                            ("Baskets", self._number(row["baskets"])),
                            ("Bought with",
                             self._count(row["links"], "item")),
                            ("Rank", str(place + 1) + " of "
                             + self._number(len(connected)))]
                        + ([("", None), ("Strongest links", None)]
                           + strongest if len(strongest) > 0 else []),
                        notes, "Click the bar again to see all items."),
                        lambda: self._see_links_button(chosen))
            self._table(table)
            st.caption("Counted over strong links only: over every link "
                       "the best-sellers would simply come first. Bought "
                       "with counts every item it shares a basket with.")

    def _common_pairs(self, overview):
        """Every trusted pair, most baskets first."""
        pairs = overview["pairs"]
        with st.container(border=True, key="bi-box-links-pairs"):
            controls = self._box_head("links-pairs", "Common pairs",
                                      "Pairs bought together most often")
            with controls[0]:
                rows = self._rows_control(
                    "links_pairs_rows", len(pairs),
                    self._settings.starting_rows)
            shown = pairs[:rows]
            table = []
            chart_rows = []
            for pair in shown:
                name = pair["first"] + " + " + pair["second"]
                table.append({
                    "Pair": name, "Baskets": pair["together"],
                    "% of baskets": self._visualisation_service.share_text(
                        pair["share"]),
                    "Lift": pair["lift"]})
                chart_rows.append({"Label": name,
                                   "Baskets": pair["together"]})
            with controls[1]:
                self._download_button(table, "common combinations", True,
                                      "CSV")
            chosen = self._chosen("pairs", [row["Label"]
                                            for row in chart_rows],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Baskets", chosen, "Pair"), "pairs",
                    self.STORE)
            with side_column:
                if chosen is None:
                    first = pairs[0]
                    st.html(self._panel(
                        "Common pairs", self._number(len(pairs)),
                        "pairs share " + str(self._settings.link_minimum)
                        + " or more baskets", [
                            ("Most common",
                             self._number(first["together"]) + " baskets")],
                        [self._name(first["first"]) + " + "
                         + self._name(first["second"]) + ". Most of the top "
                         "pairs are best-sellers meeting by chance (lift "
                         "below 1)."],
                        "Click a bar to see a pair."))
                else:
                    pair = [entry for entry in shown
                            if entry["first"] + " + " + entry["second"]
                            == chosen][0]
                    self._side_with_buttons("pairs", self._panel(
                        self._name(chosen), self._number(pair["together"]),
                        "baskets together", [
                            ("Of all baskets",
                             self._visualisation_service.share_text(
                                 pair["share"])),
                            ("Of " + self._name(pair["first"]) + " baskets",
                             str(pair["confidence first to second"]) + "%"),
                            ("Of " + self._name(pair["second"]) + " baskets",
                             str(pair["confidence second to first"]) + "%"),
                            ("Lift", str(pair["lift"]))],
                        [self._lift_words(pair["lift"])],
                        "Click the bar again to see all pairs."),
                        lambda: (self._see_links_button(pair["first"]),
                                 self._see_links_button(pair["second"],
                                                        "secondary")))
            self._table(table)
            st.caption("Lift above 1: bought together more often than "
                       "chance; below 1: less often.")

    def _see_links_button(self, item, kind="primary"):
        """Show the "See links for ..." button that opens item."""
        st.button("See links for " + item, type=kind, width="stretch",
                  key="see_links_" + item, on_click=self._open, args=(item,),
                  help="See links for " + item)

    def _lift_words(self, lift):
        """Return a lift in plain words."""
        if self._is_strong_lift(lift):
            return "Bought together well above chance: a strong link."
        if lift >= 1:
            return "Bought together a little more often than chance."
        return ("Bought together less often than chance would give: both "
                "are bought so often that they meet anyway.")

    def _is_strong_lift(self, lift):
        """Return True if lift is at least the strong lift setting."""
        return lift >= self._settings.strong_lift

    # One item's view

    def _item_view(self, item, items, basket_filter, overview):
        """Show what item's buyers also bought and its related items."""
        st.button("All items", icon=":material/arrow_back:", key="links_back",
                  on_click=self._back, type="tertiary")
        links = self._algorithm_service.item_links(
            item, self.MOST_ALSO_BOUGHT, basket_filter)
        facts = links["facts"]
        strong = 0
        for row in links["related"]:
            if row["step"] == 1:
                strong = strong + 1
        baskets = 0
        for row in items:
            if row["item"] == item:
                baskets = row["baskets"]
        hero, search = st.columns([3, 2], vertical_alignment="bottom")
        hero.html(
            '<div class="bi-k">Items linked to</div>'
            '<div class="bi-item">' + self._name(item) + '</div>'
            '<div class="bi-facts"><b>' + self._number(baskets)
            + '</b> baskets · bought with <b>' + self._number(facts["degree"])
            + '</b> different items · <b>' + str(strong) + '</b> '
            + self._word(strong, "strong link") + '</div>')
        with search.container(horizontal=True, horizontal_alignment="right"):
            self._search(items)
        self._also_bought(item, links["also_bought"])
        self._related_items(item, links["related"])

    def _also_bought(self, item, also_bought):
        """Show what customers who bought item also bought, highest lift
        first. Clicking a bar moves the page to that item."""
        minimum = str(self._settings.link_minimum)
        with st.container(border=True, key="bi-box-links-also"):
            controls = self._box_head(
                "links-also", "Also bought",
                "Customers who bought " + item + " also bought")
            if len(also_bought) == 0:
                st.html('<p class="bi-text">' + self._name(self._capital(
                    item)) + " is not bought with any item in " + minimum
                    + " or more baskets, so there is nothing reliable to "
                    "rank.</p>")
                return
            with controls[0]:
                rows = st.number_input(
                    "Rows to show", min_value=1,
                    max_value=min(self.MOST_ALSO_BOUGHT, len(also_bought)),
                    value=min(self._settings.starting_rows,
                              len(also_bought)), step=1, key="links_rows",
                    width=200)
            shown = also_bought[:rows]
            table = []
            chart_rows = []
            for row in shown:
                table.append({"Item": row["item"],
                              "Baskets together": row["together"],
                              "Confidence": str(row["confidence"]) + "%",
                              "Lift": row["lift"]})
                chart_rows.append({"Label": row["item"],
                                   "Lift": row["lift"],
                                   "Baskets together": row["together"]})
            with controls[1]:
                self._download_button(table, "also bought with " + item,
                                      True, "CSV")
            moved = self._chosen("also", [row["item"] for row in shown],
                                 self.STORE)
            if moved is not None:
                # A click on a bar moves the page to that item.
                self._open(moved)
                st.rerun()
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Lift", None), "also", self.STORE)
            top = also_bought[0]
            side_column.html(self._panel(
                "Strongest partner", str(top["lift"]) + "×",
                self._name(top["item"]) + " is bought with "
                + self._name(item) + " " + str(top["lift"])
                + " times as often as chance would give", [
                    ("Baskets together", self._number(top["together"])),
                    ("Items shown", self._number(len(shown)))],
                ["Lift above 1: bought together more often than chance. "
                 "Confidence: the share of " + self._name(item)
                 + "'s baskets that also hold the item."],
                "Click a bar to move to that item."))
            self._table(table)

    def _related_items(self, item, related):
        """Show the breadth-first search from item: the rings drawing
        beside a side panel, the table under them, and a box to move to
        a related item."""
        with st.container(border=True, key="bi-box-links-related"):
            controls = self._box_head(
                "links-related", "Related items",
                "Linked to " + item + ", up to "
                + self._count(self._settings.related_steps, "step"))
            if len(related) == 0:
                st.html('<p class="bi-text">No item is strongly linked to '
                        + self._name(item) + " (a lift of at least "
                        + str(self._settings.strong_lift) + " from "
                        + str(self._settings.link_minimum)
                        + " or more baskets), so there is nothing to "
                        "follow.</p>")
                return
            table = []
            for row in related:
                table.append({"Item": row["item"], "Step": row["step"],
                              "Linked through": row["through"],
                              "Lift": row["lift"]})
            with controls[0]:
                st.selectbox(
                    "Move to", [row["item"] for row in related], index=None,
                    placeholder="Move to a related item",
                    key="links_move", on_change=self._moved,
                    label_visibility="collapsed", width=220)
            with controls[1]:
                self._download_button(table, "related to " + item, True,
                                      "CSV")
            steps = {}
            for row in related:
                steps[row["step"]] = steps.get(row["step"], 0) + 1
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                # Its own size, not the column's, so the rings stay round.
                # (Its dots cannot be clicked: Streamlit does not report
                # clicks on a chart made of several layers.)
                st.altair_chart(
                    self._visualisation_service.related_items_chart(
                        item, related), use_container_width=False)
            rows = []
            for step in sorted(steps):
                rows.append(("Step " + str(step),
                             self._count(steps[step], "item")))
            side_column.html(self._panel(
                "Related items", self._number(len(related)),
                self._word(len(related), "item") + " within "
                + self._count(self._settings.related_steps, "step"), rows,
                ["Found by breadth-first search over strong links: step 1 "
                 "is strongly linked to " + self._name(item) + ", and each "
                 "later step to an item of the step before."],
                "Inner ring: step 1. Thicker line, higher lift."))
            self._table(table)

    def _moved(self):
        """Open the item picked in "Move to a related item"."""
        picked = st.session_state["links_move"]
        if picked is not None:
            self._open(picked)
        st.session_state["links_move"] = None

    def _how_the_graph_works(self, facts):
        """Explain the item graph and the search, with live figures."""
        with st.container(border=True, key="bi-box-links-graph"):
            self._box_head("links-graph", "Item links",
                           "How the item graph works")
            st.html(
                '<p class="bi-text">Every item is a point (a node) in a '
                "graph, and every pair of items bought in the same basket "
                "is joined by a link (an edge). A link's weight is the "
                "number of baskets that hold both items. The graph is kept "
                "as an adjacency list: a dictionary giving each item its "
                "linked items and weights.</p>"
                '<p class="bi-text">This graph holds '
                + self._count(facts["items"], "item") + " joined by "
                + self._count(facts["pairs"], "pair") + ". "
                + self._count(facts["trusted_pairs"], "pair")
                + " share " + str(self._settings.link_minimum)
                + " or more baskets, and "
                + self._count(facts["strong_links"], "link")
                + " are strong (a lift of at least "
                + str(self._settings.strong_lift) + ").</p>"
                '<p class="bi-text">Related items are found by '
                "breadth-first search: start at the chosen item, visit "
                "every strong link (step 1), then the strong links of "
                "those items (step 2), and so on up to "
                + self._count(self._settings.related_steps, "step")
                + ", using a queue so items are visited one step at a time "
                "and a record so none is visited twice. The strongest "
                "links are visited first. Building the graph takes about "
                "k × k steps for a basket of k items, and the search looks "
                "at each item and link at most once: O(items + links).</p>")

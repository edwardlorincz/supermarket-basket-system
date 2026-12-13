"""The Item links page: how items go together, from the item graph of
the baskets that pass the filters shared with Records and Statistics.

The page opens on an overview of every item, laid out like the
Statistics page: Most connected (the items with the most strong links)
and Common pairs (every trusted pair). Clicking a bar describes it in
the side panel, and a green "See links for ..." button opens that item;
the search box opens any item at once. An item's view shows what its
buyers also bought and the related items found by the breadth-first
search, with "All items" to go back.

Drawn with HTML bars, side panels that
open with what they count, lift marked in the tables, an item's tables
whose rows move to that item, the rings drawing, and How
the item graph works as a fold.
"""

import base64
import math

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
    # ScreenPart._picked).
    STORE = "links"

    # The width of the names beside the bars, in pixels:
    # items, and the longer pairs of items.
    ITEM_LABELS = 176
    PAIR_LABELS = 297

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
        st.html(
            '<p class="bi-context bi-links-ctx">Linking the items in '
            + self._bold_count(facts["baskets"], "basket") + ": "
            + self._bold_count(facts["items"], "item") + ", "
            + self._bold_count(facts["trusted_pairs"], "trusted pair")
            + ", " + self._bold_count(facts["strong_links"], "strong link")
            + ".</p>")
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

    def _bold_count(self, count, word):
        """Return a count in bold and its word, such as "<b>167</b>
        items", for the line under the title."""
        return ("<b>" + self._number(count) + "</b> "
                + self._word(count, word))

    def _possessive(self, item):
        """Return an item's name as a possessive: "sausage's", but
        "other vegetables'" for a name ending in s."""
        if item.endswith("s"):
            return self._name(item) + "'"
        return self._name(item) + "'s"

    def _lift_text(self, lift):
        """Return a lift to two decimal places, such as "1.80", so a
        column of lifts lines up and 1.8 does not look less exact than
        1.84."""
        return "{:.2f}".format(lift)

    def _cell(self, heading, value, commas=True):
        """Mark each lift in a table: a green chip for a
        strong link, a grey one otherwise; and a pair's "+" in grey."""
        if heading == "Lift" and isinstance(value, (int, float)):
            kind = "hi" if self._is_strong_lift(value) else "lo"
            return ('<span class="bi-lift ' + kind + '">'
                    + self._lift_text(value)
                    + '</span>')
        if heading == "Pair" and " + " in str(value):
            first, second = str(value).split(" + ", 1)
            return (self._name(first) + ' <span class="bi-plus">+</span> '
                    + self._name(second))
        return super()._cell(heading, value, commas)

    # Moving between the overview and an item

    def _search(self, items):
        """Show the search box that opens any item: every item, most
        bought first, with its baskets; typing narrows the list."""
        counts = {}
        for row in items:
            counts[row["item"]] = row["baskets"]
        labels = self._search_labels(counts)
        st.selectbox(
            "Go to an item", [row["item"] for row in items], index=None,
            placeholder="Go to an item: search " + self._number(len(items)),
            format_func=lambda name: labels[name],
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
        # The search box sits on the tabs' line, at the right;
        # the page's style places it there.
        with st.container(key="bi-links-search"):
            self._search(items)
        tabs = st.tabs(["Most connected", "Common pairs"])
        with tabs[0]:
            self._most_connected(overview)
        with tabs[1]:
            self._common_pairs(overview)

    def _most_connected(self, overview):
        """Every item by its strong links."""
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
            chosen = self._picked(self.STORE, "connected",
                                  [row["item"] for row in shown])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._ranking_bars(self.STORE, "connected", [
                    (row["item"], row["strong_links"]) for row in shown],
                    chosen, self.ITEM_LABELS)
            with side_column:
                if chosen is None:
                    none = 0
                    for row in connected:
                        if row["strong_links"] == 0:
                            none = none + 1
                    st.html(self._intro_panel(
                        "Strong links",
                        "A strong link is a pair bought together at least "
                        + str(self._settings.strong_lift) + " times as "
                        "often as chance (lift "
                        + str(self._settings.strong_lift) + " or more), in "
                        + str(self._settings.link_minimum)
                        + " or more baskets.", [
                            ("Strong links in all", self._number(
                                overview["facts"]["strong_links"])),
                            ("Most strong links", self._name(
                                connected[0]["item"]) + ", "
                             + str(connected[0]["strong_links"])),
                            ("Items with none", self._number(none) + " of "
                             + self._number(len(connected)))],
                        "", "Click a bar to see that item."))
                else:
                    place = [row["item"] for row in connected].index(chosen)
                    row = connected[place]
                    strongest = []
                    for link in row["strongest"]:
                        strongest.append((self._name(link["item"]),
                                          "lift "
                                          + self._lift_text(link["lift"])))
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
            st.html('<p class="bi-cap">Counted over strong links only: '
                    "over every link the best-sellers would simply come "
                    'first. "Bought with" counts every item it shares a '
                    "basket with.</p>")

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
            chosen = self._picked(self.STORE, "pairs",
                                  [row["Label"] for row in chart_rows])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._ranking_bars(self.STORE, "pairs", [
                    (row["Label"], row["Baskets"]) for row in chart_rows],
                    chosen, self.PAIR_LABELS)
            with side_column:
                if chosen is None:
                    first = pairs[0]
                    st.html(self._intro_panel(
                        "Common pairs",
                        "Pairs of items bought in the same basket, most "
                        "baskets first. A pair counts once it shares "
                        + str(self._settings.link_minimum)
                        + " or more baskets.", [
                            ("Pairs that count", self._number(len(pairs))),
                            ("Most common",
                             self._number(first["together"]) + " baskets")],
                        self._name(first["first"]) + " + "
                        + self._name(first["second"]),
                        "Most of the top pairs are best-sellers meeting by "
                        "chance (lift below 1). Click a bar to see a pair."))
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
                            ("Lift", self._lift_text(pair["lift"]))],
                        [self._lift_words(pair["lift"])],
                        "Click the bar again to see all pairs."),
                        lambda: (self._see_links_button(pair["first"]),
                                 self._see_links_button(pair["second"],
                                                        "secondary")))
            self._table(table)
            st.html('<p class="bi-cap">Lift above 1: bought together more '
                    "often than chance; below 1: less often.</p>")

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
                  on_click=self._back)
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
        first, as a table whose rows move the page to that
        item."""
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
            lines = []
            for row in shown:
                table.append({"Item": row["item"],
                              "Baskets together": row["together"],
                              "Confidence": str(row["confidence"]) + "%",
                              "Lift": row["lift"]})
                lines.append(([self._name(row["item"]),
                               self._number(row["together"]),
                               str(row["confidence"]) + "%",
                               self._cell("Lift", row["lift"])],
                              row["item"]))
            with controls[1]:
                self._download_button(table, "also bought with " + item,
                                      True, "CSV")
            self._row_table("links_also", [
                ("Item", "2.2fr", False), ("Baskets together", "1fr", True),
                ("Confidence", "1fr", True), ("Lift", "0.8fr", True)],
                lines, self._open)
            st.html('<p class="bi-cap">Highest lift first. Lift above 1: '
                    "bought together more often than chance. Confidence: "
                    "the share of " + self._possessive(item) + " baskets that "
                    "also hold the item. Only items bought together in "
                    + minimum + " or more baskets. Click a row to move to "
                    "that item.</p>")

    def _related_items(self, item, related):
        """Show the breadth-first search from item: the rings drawing
        beside the table. A click on a ring's item or on
        a row moves the page to that item."""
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
            lines = []
            for row in related:
                table.append({"Item": row["item"], "Step": row["step"],
                              "Linked through": row["through"],
                              "Lift": row["lift"]})
                lines.append(([self._name(row["item"]), str(row["step"]),
                               self._name(row["through"]),
                               self._cell("Lift", row["lift"])],
                              row["item"]))
            with controls[1]:
                self._download_button(table, "related to " + item, True,
                                      "CSV")
            rings_column, table_column = st.columns([1.1, 1], gap="medium")
            with rings_column:
                self._rings(item, related)
                st.html('<p class="bi-cap">Inner ring: step 1. Outer ring: '
                        "step 2. Thicker line, higher lift. Click an item "
                        "to move to it.</p>")
            with table_column:
                self._row_table("links_related", [
                    ("Item", "1.7fr", False), ("Step", "0.4fr", True),
                    ("Linked through", "1.7fr", False),
                    ("Lift", "0.7fr", True)], lines, self._open)
            st.html('<p class="bi-cap">Found by breadth-first search over '
                    "strong links (lift " + str(self._settings.strong_lift)
                    + " or more, from " + str(self._settings.link_minimum)
                    + " or more baskets). Click a row to move to that "
                    "item.</p>")

    # The rings drawing's size and its rings' radii.
    RINGS_WIDTH = 640
    RINGS_HEIGHT = 420
    FIRST_RING = 105
    RING_GAP = 70

    def _ring_places(self, related):
        """Return where each item of the drawing goes: step 1 evenly
        round the inner ring, from the top; each later item on the next
        ring, close to the item it is linked through.
        The chosen item is in the middle, at (0, 0)."""
        places = {}
        first = [row for row in related if row["step"] == 1]
        for number in range(len(first)):
            angle = number / len(first) * 2 * math.pi - math.pi / 2
            places[first[number]["item"]] = (
                self.FIRST_RING * math.cos(angle),
                self.FIRST_RING * math.sin(angle))
        steps = sorted(set(row["step"] for row in related))
        for step in steps[1:]:
            radius = self.FIRST_RING + (step - 1) * self.RING_GAP
            children = {}
            for row in related:
                if row["step"] == step:
                    children.setdefault(row["through"], []).append(row)
            for through in children:
                x, y = places.get(through, (1, 0))
                middle = math.atan2(y, x)
                kids = children[through]
                spread = min(0.32, 1.6 / len(kids))
                for number in range(len(kids)):
                    angle = middle + (number - (len(kids) - 1) / 2) * spread
                    places[kids[number]["item"]] = (radius * math.cos(angle),
                                                    radius * math.sin(angle))
        return places

    def _rings(self, item, related):
        """Draw the rings: the chosen item in the middle, its strong
        links round it, a line to each from the item it is linked
        through (thicker for a higher lift), with a button that cannot
        be seen over each item's dot so a click moves to it."""
        places = self._ring_places(related)
        steps = max(row["step"] for row in related)
        middle_x = self.RINGS_WIDTH / 2
        height = max(self.RINGS_HEIGHT, 2 * (self.FIRST_RING + (steps - 1)
                                              * self.RING_GAP) + 70)
        middle_y = height / 2
        drawing = ""
        for step in range(1, steps + 1):
            drawing = (drawing + '<circle cx="' + str(middle_x) + '" cy="'
                       + str(middle_y) + '" r="'
                       + str(self.FIRST_RING + (step - 1) * self.RING_GAP)
                       + '" fill="none" stroke="#EFE8DA" '
                       'stroke-dasharray="4 5"/>')
        places[item] = (0, 0)
        for row in related:
            start = places.get(row["through"], (0, 0))
            end = places[row["item"]]
            colour = "#2F6B3F" if row["step"] == 1 else "#A9CBB0"
            drawing = (drawing + '<line x1="'
                       + str(round(middle_x + start[0], 1))
                       + '" y1="' + str(round(middle_y + start[1], 1))
                       + '" x2="' + str(round(middle_x + end[0], 1))
                       + '" y2="' + str(round(middle_y + end[1], 1))
                       + '" stroke="' + colour + '" stroke-width="'
                       + str(row["lift"]) + '"/>')
        style = ""
        for number in range(len(related)):
            row = related[number]
            x = middle_x + places[row["item"]][0]
            y = middle_y + places[row["item"]][1]
            colour = "#2F6B3F" if row["step"] == 1 else "#A9CBB0"
            right = x >= middle_x
            drawing = (drawing + '<circle cx="' + str(round(x, 1)) + '" cy="'
                       + str(round(y, 1)) + '" r="9" fill="' + colour
                       + '"/><text x="'
                       + str(round(x + (13 if right else -13), 1))
                       + '" y="' + str(round(y + 4, 1)) + '" text-anchor="'
                       + ("start" if right else "end") + '" font-size="12" '
                       'font-weight="600" fill="#1F2A24">'
                       + self._name(row["item"]) + '</text>')
            style = (style + '.st-key-links_ring_' + str(number) + '{left:'
                     + str(round(x * 100 / self.RINGS_WIDTH, 2))
                     + '%;top:' + str(round(y * 100 / height, 2)) + '%}')
        name = item if len(item) <= 12 else item[:11] + "…"
        drawing = (drawing + '<circle cx="' + str(middle_x) + '" cy="'
                   + str(middle_y) + '" r="34" fill="#1F2A24"/><text x="'
                   + str(middle_x) + '" y="' + str(middle_y + 4)
                   + '" text-anchor="middle" font-size="12" font-weight="800" '
                   'fill="#FBF6EC">' + self._name(name) + '</text>')
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '
               + str(self.RINGS_WIDTH) + ' ' + str(round(height)) + '" '
               'font-family="Helvetica, Arial, sans-serif">' + drawing
               + '</svg>')
        # As the tree on Statistics: st.html does not draw SVG written
        # into the page, so the drawing is given as a picture.
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        with st.container(key="bi-rings"):
            st.html('<img class="bi-rings-img" alt="Items linked to '
                    + self._name(item) + '" src="data:image/svg+xml;base64,'
                    + encoded + '">')
            st.html('<style>' + style + '</style>')
            for number in range(len(related)):
                st.button("Move to " + related[number]["item"],
                          key="links_ring_" + str(number),
                          on_click=self._open,
                          args=(related[number]["item"],))

    def _how_the_graph_works(self, facts):
        """Explain the item graph and the search, with live figures."""
        with st.container(key="bi-links-how"), \
                st.expander("How the item graph works"):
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

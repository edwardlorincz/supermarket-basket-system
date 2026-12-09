"""The Statistics page: four tabs of statistics (Items, Members, Baskets,
Activity), all following the Filters bar.

Redesigned in build log entry 256 from the agreed mockup (build note
13). Every statistic is a white section like the Overview's: a grey
label, a title and pill controls on the right, the chart beside a cream
side panel, and the table under them, split into two halves when it is
long. One rule runs through the whole page: clicking a bar chooses it
and the side panel describes it; the page is filtered only by pressing
the green "Filter the page by ..." button under that description. When
a filter is on, the page says so in words.
"""

import base64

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

    # Where the page keeps the bar chosen on each chart (see
    # ScreenPart._chosen).
    STORE = "statistics"

    # How many levels of the search tree "How the ranking works" lists.
    TREE_LEVELS_SHOWN = 5

    # A table longer than this is split into two halves side by side, so
    # a section stays short (build note 13).
    HALF = 12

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

        if basket_filter.is_empty():
            context = ("Counting " + self._count(totals["baskets"], "basket")
                       + " from " + self._count(totals["members"], "member"))
        else:
            context = ("Showing only the "
                       + self._count(totals["baskets"], "basket") + " "
                       + self._what(basket_filter) + ", from "
                       + self._count(totals["members"], "member"))
        st.caption(context)

        tabs = st.tabs(["Items", "Members", "Baskets", "Activity"])
        drawers = [self._items_tab, self._members_tab, self._baskets_tab,
                   self._activity_tab]
        for number in range(len(tabs)):
            with tabs[number]:
                try:
                    drawers[number](basket_filter, totals)
                except (BasketRepositoryError, DatabaseManagerError,
                        BasketAnalyticsError, AlgorithmServiceError) as error:
                    st.error(self._plain(str(error)))

    # The Items tab

    def _items_tab(self, basket_filter, totals):
        """Show the most and least purchased items, from the search tree,
        and how the ranking works."""
        fewest = st.session_state.get("items_fewest")
        most = st.session_state.get("items_most")
        reason = self._input_validator_reason(fewest, most)
        everything = self._algorithm_service.all_items(basket_filter)
        # The filtered item would be in every basket counted, so it is
        # left out of the lists (build note 13).
        item = basket_filter.item
        listed = 0
        for row in everything:
            if row["item"] != item and self._in_range(row["baskets"],
                                                      fewest, most):
                listed = listed + 1

        with st.container(border=True, key="bi-box-items-most"):
            title = "Most purchased items"
            if item is not None:
                title = "Bought with " + item
            controls = self._box_head("items-most", "Items", title, (2, 5))
            with controls[0]:
                rows = self._rows_control("items_rows", max(listed, 1))
                self._range_control()
            if reason is not None:
                st.error(self._plain(reason))
                return
            if listed == 0:
                st.info(self._empty_range_text(fewest, most))
                return
            result = self._items_listed(basket_filter, fewest, most, rows,
                                        item)
            table = self._item_table(result["most"], basket_filter, totals)
            with controls[1]:
                self._download_button(table, "most purchased", True, "CSV")
            self._item_section(result["most"], "most", basket_filter, totals,
                               self._items_side(result["most"], listed,
                                                totals, basket_filter,
                                                "most"))
            self._table(table)

        with st.container(border=True, key="bi-box-items-least"):
            title = "Least purchased items"
            if item is not None:
                title = "Least often bought with " + item
            controls = self._box_head("items-least", "Items", title)
            with controls[0]:
                least_rows = self._rows_control("items_least_rows",
                                                max(listed, 1))
            least = self._items_listed(basket_filter, fewest, most,
                                       least_rows, item)["least"]
            table = self._item_table(least, basket_filter, totals)
            with controls[1]:
                self._download_button(table, "least purchased", True, "CSV")
            self._item_section(least, "least", basket_filter, totals,
                               self._items_side(least, listed, totals,
                                                basket_filter, "least"))
            self._table(table)

        with st.container(border=True, key="bi-box-items-tree"):
            self._box_head("items-tree", "Items", "How the ranking works")
            result = self._algorithm_service.item_statistics(
                basket_filter, None, None, 1)
            text_column, side_column = self._chart_and_side()
            with text_column:
                self._how_the_ranking_works(result)
            fewest = "the fewest possible"
            if result["height"] != result["best_height"]:
                fewest = ("the fewest possible is "
                          + str(result["best_height"]))
            side_column.html(self._panel(
                "Levels", str(result["height"]),
                fewest + " for " + self._number(result["worst_height"])
                + " counts", [
                    ("Different counts", self._number(result["worst_height"])),
                    ("Built as a list",
                     self._count(result["worst_height"], "level"))],
                [], "Both lists above come from one walk of this tree."))

    def _input_validator_reason(self, fewest, most):
        """Return why the range typed is not valid, or None. The service
        checks it again; asking first lets the page say so above the
        lists instead of in place of them."""
        if fewest is not None and most is not None and fewest > most:
            return ("The first number of the range must not be bigger "
                    "than the second (" + str(fewest) + " to " + str(most)
                    + " baskets).")
        return None

    def _in_range(self, baskets, fewest, most):
        """Return True if an item bought in baskets baskets is inside the
        range typed (None leaves an end open)."""
        if fewest is not None and baskets < fewest:
            return False
        if most is not None and baskets > most:
            return False
        return True

    def _empty_range_text(self, fewest, most):
        """Return the note for a range no item is in."""
        if fewest is not None and most is not None:
            return ("No items were bought in " + str(fewest) + " to "
                    + str(most) + " baskets.")
        if fewest is not None:
            return ("No items were bought in " + str(fewest)
                    + " or more baskets.")
        return "No items were bought in " + str(most) + " or fewer baskets."

    def _items_listed(self, basket_filter, fewest, most, rows, item):
        """Return the most and least purchased items in the range, rows of
        each, without the filtered item. One more is asked for when an
        item filter is on, as that item is taken out."""
        asked = rows
        if item is not None:
            asked = rows + 1
        result = self._algorithm_service.item_statistics(
            basket_filter, fewest, most, asked)
        kept = {}
        for name in ["most_purchased", "least_purchased"]:
            kept[name] = []
            for row in result[name]:
                if row["item"] != item and len(kept[name]) < rows:
                    kept[name].append(row)
        return {"most": kept["most_purchased"],
                "least": kept["least_purchased"],
                "result": result}

    def _item_table(self, rows, basket_filter, totals):
        """Return item rows as table rows. With an item filter the
        columns say what is counted (build note 13): baskets with both
        items, their share of the filtered item's baskets, and the item's
        share of every basket."""
        table = []
        item = basket_filter.item
        every = {}
        if item is not None:
            all_baskets = 0
            for row in self._basket_analytics.basket_size_summary(
                    Filter())["per_size"]:
                all_baskets = all_baskets + row["baskets"]
            for row in self._algorithm_service.all_items(Filter()):
                every[row["item"]] = self._percent(row["baskets"],
                                                   all_baskets)
        for row in rows:
            share = self._visualisation_service.share_text(row["share"])
            if item is None:
                table.append({"Item": row["item"], "Baskets": row["baskets"],
                              "% of baskets": share,
                              "Quantity": row["quantity"]})
            else:
                table.append({"Item": row["item"],
                              "Baskets with both": row["baskets"],
                              "% of " + item + " baskets": share,
                              "% of all baskets": every.get(row["item"], "")})
        return table

    def _item_section(self, rows, chart, basket_filter, totals, overall):
        """Draw an item list's chart and side panel: the panel describes
        the whole list, or the item chosen on the chart with its Filter
        button and a link to Item links."""
        names = [row["item"] for row in rows]
        chosen = self._chosen(chart, names, self.STORE)
        chart_rows = []
        for row in rows:
            chart_rows.append({
                "Label": row["item"], "Baskets": row["baskets"],
                "% of baskets": self._visualisation_service.share_text(
                    row["share"])})
        chart_column, side_column = self._chart_and_side()
        with chart_column:
            self._clickable(self._visualisation_service.overview_ranking_chart(
                chart_rows, "Baskets", chosen), chart, self.STORE)
        with side_column:
            if chosen is None:
                st.html(overall)
                return
            st.html(self._item_profile(chosen, basket_filter, totals))
            self._filter_button(chosen, item=chosen)
            self._page_link("Item links", "Open in Item links")

    def _items_side(self, rows, listed, totals, basket_filter, which):
        """Return the side panel for a whole item list."""
        first = rows[0]
        last = rows[-1]
        notes = ["An item's count is the number of baskets it is in."]
        if basket_filter.item is not None:
            notes = ["Only the " + self._count(totals["baskets"], "basket")
                     + " that contain " + self._name(basket_filter.item)
                     + " are counted. Each number is how many of them also "
                     "hold that item."]
        heading = "Most purchased"
        if which == "least":
            heading = "Least purchased"
        return self._panel(
            "Items shown", self._number(len(rows)),
            "of " + self._count(listed, "item"), [
                (heading, self._name(first["item"]) + " · "
                 + self._number(first["baskets"])),
                ("Last shown", self._name(last["item"]) + " · "
                 + self._number(last["baskets"]))],
            notes, "Click a bar to see that item.")

    def _item_profile(self, item, basket_filter, totals):
        """Return the side panel for one item, under the filters on the
        page: its baskets and share, rank, buyers, how many of them
        bought it again, and what it is most often bought with."""
        everything = self._algorithm_service.all_items(basket_filter)
        place = [row["item"] for row in everything].index(item)
        row = everything[place]
        with_item = self._with(basket_filter, item=item)
        buyers = self._basket_analytics.filter_totals(with_item)["members"]
        again = 0
        repeats = self._basket_analytics.repeat_purchases(
            basket_filter, len(everything))
        for entry in repeats["items"]:
            if entry["item"] == item:
                again = entry["members"]
        together = []
        for entry in self._algorithm_service.all_items(with_item):
            if entry["item"] != item and len(together) < 3:
                together.append(self._name(entry["item"]) + " "
                                + self._number(entry["baskets"]))
        rows = [("Rank", str(place + 1) + " of "
                 + self._number(len(everything))),
                ("Members who bought it", self._number(buyers))]
        if buyers > 0:
            rows.append(("Bought it again", self._number(again) + " · "
                         + self._percent(again, buyers, 0)))
        notes = []
        if len(together) > 0:
            notes.append("Most often bought with " + ", ".join(together)
                         + ".")
        return self._panel(
            self._name(item), self._number(row["baskets"]),
            "baskets, " + self._visualisation_service.share_text(row["share"])
            + " of " + self._the_baskets(basket_filter), rows, notes,
            "Click the bar again to go back.")

    def _how_the_ranking_works(self, result):
        """Explain the search tree and draw its top levels, using the
        tree just built (the mockup's drawing)."""
        fewest = "the fewest possible"
        if result["height"] != result["best_height"]:
            fewest = "the fewest possible is " + str(result["best_height"])
        st.html(
            '<p class="bi-text">The items are kept in a binary search '
            "tree. Each node is a number of baskets, and items bought in "
            "the same number of baskets share a node. Smaller counts go "
            "left and larger ones right, so reading the tree left to "
            "right gives the items from least to most purchased. Both "
            "lists come from that one walk.</p>"
            '<p class="bi-text">This tree holds <b>'
            + self._count(result["worst_height"], "different count")
            + " in " + self._count(result["height"], "level") + "</b>, "
            + fewest + ". The middle count is added first, then the "
            "middle of each half. Added smallest first, it would need "
            + self._count(result["worst_height"], "level")
            + " and work like a list.</p>")
        levels = result["levels"][:self.TREE_LEVELS_SHOWN]
        st.html(self._tree_picture(levels))
        st.caption("The top " + self._count(len(levels), "level")
                   + " of the tree. Each number is a basket count.")

    def _tree_picture(self, levels):
        """Return a drawing of the tree's top levels: the root in leaf
        green, every other node a pale green circle with its count, a
        line from each node to its two children. Each level is spread
        evenly across the width, which places a full level under its
        parents; a level that is not full is drawn without lines."""
        width = 900
        gap = 46
        height = 30 + gap * (len(levels) - 1) + 24
        places = []
        for depth in range(len(levels)):
            row = []
            for place in range(len(levels[depth])):
                row.append(((place + 0.5) * width / len(levels[depth]),
                            22 + depth * gap))
            places.append(row)
        drawing = ""
        for depth in range(len(levels) - 1):
            if len(levels[depth + 1]) != 2 * len(levels[depth]):
                continue
            for place in range(len(levels[depth])):
                x, y = places[depth][place]
                for child in [2 * place, 2 * place + 1]:
                    to_x, to_y = places[depth + 1][child]
                    drawing = (drawing + '<line x1="' + str(round(x))
                               + '" y1="' + str(y) + '" x2="'
                               + str(round(to_x)) + '" y2="' + str(to_y)
                               + '" stroke="#CFC6B3" stroke-width="1"/>')
        for depth in range(len(levels)):
            radius = max(9, 16 - depth * 2)
            size = max(8, 12 - depth)
            fill = "#E3F0E5"
            ink = "#1F2A24"
            if depth == 0:
                fill = "#2F6B3F"
                ink = "#FFFFFF"
            for place in range(len(levels[depth])):
                x, y = places[depth][place]
                drawing = (drawing + '<circle cx="' + str(round(x))
                           + '" cy="' + str(y) + '" r="' + str(radius)
                           + '" fill="' + fill + '"/><text x="'
                           + str(round(x)) + '" y="' + str(y + size * 0.35)
                           + '" text-anchor="middle" font-size="'
                           + str(size) + '" font-weight="700" fill="' + ink
                           + '">' + str(levels[depth][place]) + '</text>')
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '
               + str(width) + ' ' + str(height) + '" font-family="'
               'Helvetica, Arial, sans-serif">' + drawing + '</svg>')
        # st.html does not draw SVG written into the page, so the drawing
        # is given as a picture made from its text, as on the Overview.
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        return ('<img class="bi-tree" alt="The top of the search tree" '
                'src="data:image/svg+xml;base64,' + encoded + '">')

    # The Members tab

    def _members_tab(self, basket_filter, totals):
        """Show the most active members, how many baskets members have,
        and what members bought again."""
        item = basket_filter.item
        with st.container(border=True, key="bi-box-members-active"):
            title = "Most active members"
            if item is not None:
                title = "Most active members buying " + item
            controls = self._box_head("members-active", "Members", title)
            with controls[0]:
                rows = self._rows_control("members_rows", totals["members"])
            members = self._basket_analytics.most_active_members(
                basket_filter, rows)
            table = []
            chart_rows = []
            for member in members:
                number = str(member["member_number"])
                table.append({"Member": number, "Baskets": member["baskets"],
                              "Items bought": member["items_bought"]})
                chart_rows.append({"Label": number,
                                   "Baskets": member["baskets"],
                                   "Items bought": member["items_bought"]})
            with controls[1]:
                self._download_button(table, "most active members", True,
                                      "CSV")
            chosen = self._chosen("members", [row["Label"]
                                              for row in chart_rows],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Baskets", chosen, "Member"), "members",
                    self.STORE)
            with side_column:
                if chosen is None:
                    first = members[0]
                    st.html(self._panel(
                        "Members shown", self._number(len(members)),
                        "of " + self._count(totals["members"], "member"), [
                            ("Most baskets", str(first["member_number"])
                             + " · " + self._number(first["baskets"])),
                            ("Last shown", str(members[-1]["member_number"])
                             + " · " + self._number(members[-1]["baskets"]))],
                        ["Members with the same number of baskets are "
                         "ordered by items bought, then by number."],
                        "Click a bar to see that member."))
                else:
                    st.html(self._member_profile(int(chosen), basket_filter,
                                                 totals))
                    self._filter_button("member " + chosen,
                                        member_number=int(chosen))
            self._table(table)

        per_member = self._basket_analytics.baskets_per_member(basket_filter)
        with st.container(border=True, key="bi-box-members-per"):
            title = "Baskets per member"
            if item is not None:
                title = "Baskets with " + item + " per member"
            controls = self._box_head("members-per", "Members", title)
            table = []
            chart_rows = []
            for row in per_member:
                share = self._visualisation_service.share_text(row["share"])
                table.append({"Baskets": row["baskets"],
                              "Members": row["members"],
                              "% of members": share})
                chart_rows.append({"Label": str(row["baskets"]),
                                   "Name": str(row["baskets"]),
                                   "Members": row["members"],
                                   "% of members": share})
            with controls[1]:
                self._download_button(table, "baskets per member", True,
                                      "CSV")
            chosen = self._chosen("per_member", [row["Label"]
                                                 for row in chart_rows],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.clickable_columns_chart(
                        chart_rows, "Members", chosen), "per_member",
                    self.STORE)
            side_column.html(self._per_member_side(per_member, chosen,
                                                   totals))
            self._table(table)

        with st.container(border=True, key="bi-box-members-repeat"):
            controls = self._box_head("members-repeat", "Members",
                                      "Repeat purchases")
            # Repeat purchases always count every basket of the members,
            # so they say so when a filter is on.
            available = len(self._algorithm_service.all_items(
                basket_filter))
            repeats = self._basket_analytics.repeat_purchases(
                basket_filter, max(available, 1))
            if len(repeats["items"]) == 0:
                st.info("Nobody bought the same item twice in these "
                        "baskets.")
                return
            with controls[0]:
                rows = self._rows_control("repeat_rows",
                                          len(repeats["items"]))
            shown = repeats["items"][:rows]
            buyers = self._basket_analytics.buyers_per_item(basket_filter)
            table = []
            chart_rows = []
            for row in shown:
                table.append({
                    "Item": row["item"],
                    "Members who bought it again": row["members"],
                    "% of its buyers": self._percent(row["members"],
                                                     buyers[row["item"]])})
                chart_rows.append({"Label": row["item"],
                                   "Members": row["members"]})
            with controls[1]:
                self._download_button(table, "repeat purchases", True, "CSV")
            chosen = self._chosen("repeat", [row["Label"]
                                             for row in chart_rows],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Members", chosen), "repeat", self.STORE)
            with side_column:
                if chosen is None:
                    st.html(self._panel(
                        "Repeat buyers",
                        self._number(repeats["members_with_repeats"]),
                        "of " + self._count(repeats["members"], "member")
                        + " bought the same item in two or more baskets",
                        [("Items bought again",
                          self._number(len(repeats["items"])))],
                        ["A repeat purchase is one member buying the same "
                         "item in two or more of these baskets."],
                        "Click a bar to see that item."))
                else:
                    st.html(self._item_profile(chosen, basket_filter,
                                               totals))
                    self._filter_button(chosen, item=chosen)
            self._table(table)

    def _member_profile(self, member_number, basket_filter, totals):
        """Return the side panel for one member, under the filters on the
        page: baskets, items bought, rank, different items, items per
        basket, first and last basket, and the items they buy most."""
        with_member = self._with(basket_filter, member_number=member_number)
        mine = self._basket_analytics.filter_totals(with_member)
        ranking = self._basket_analytics.most_active_members(
            basket_filter, totals["members"])
        place = 0
        for number in range(len(ranking)):
            if ranking[number]["member_number"] == member_number:
                place = number + 1
        days = self._basket_analytics.activity(with_member,
                                               BasketAnalytics.DAY)
        favourites = []
        for entry in self._algorithm_service.all_items(with_member)[:3]:
            favourites.append(self._name(entry["item"]) + " "
                              + self._number(entry["baskets"]))
        return self._panel(
            "Member " + str(member_number), self._number(mine["baskets"]),
            self._word(mine["baskets"], "basket") + ", "
            + self._number(mine["records"]) + " items bought", [
                ("Rank", str(place) + " of "
                 + self._number(totals["members"])),
                ("Different items", self._number(mine["items"])),
                ("Items per basket",
                 str(round(mine["basket_lines"] / mine["baskets"], 1))),
                ("First basket", days[0]["date"]),
                ("Last basket", days[-1]["date"])],
            ["Buys most often: " + ", ".join(favourites) + "."],
            "Click the bar again to go back.")

    def _per_member_side(self, per_member, chosen, totals):
        """Return the side panel for baskets per member."""
        if chosen is None:
            most = per_member[0]
            for row in per_member:
                if row["members"] > most["members"]:
                    most = row
            return self._panel(
                "Members", self._number(totals["members"]),
                "with at least one of these baskets", [
                    ("Most common", self._count(most["baskets"], "basket")
                     + " · " + self._visualisation_service.share_text(
                         most["share"])),
                    ("Most baskets",
                     self._count(per_member[-1]["baskets"], "basket"))],
                [], "Click a bar to see that number of baskets.")
        row = [entry for entry in per_member
               if str(entry["baskets"]) == chosen][0]
        return self._panel(
            self._count(row["baskets"], "basket"),
            self._number(row["members"]),
            self._word(row["members"], "member") + ", "
            + self._visualisation_service.share_text(row["share"])
            + " of all members",
            [("Baskets from them",
              self._number(row["members"] * row["baskets"]))],
            [], "Click the bar again to go back.")

    # The Baskets tab

    def _baskets_tab(self, basket_filter, totals):
        """Show how many items the baskets hold."""
        summary = self._basket_analytics.basket_size_summary(basket_filter)
        with st.container(border=True, key="bi-box-baskets-sizes"):
            title = "Basket sizes"
            if not basket_filter.is_empty():
                title = "Sizes of the baskets " + self._what(basket_filter)
            controls = self._box_head("baskets-sizes", "Baskets", title)
            table = []
            for row in summary["per_size"]:
                table.append({"Different items": row["size"],
                              "Baskets": row["baskets"],
                              "% of baskets": self._visualisation_service
                              .share_text(row["share"])})
            with controls[1]:
                self._download_button(table, "basket sizes", True, "CSV")
            sizes = [str(row["size"]) for row in summary["per_size"]]
            chosen = self._chosen("sizes", sizes, self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(self._visualisation_service
                                .overview_sizes_chart(summary["per_size"],
                                                      chosen),
                                "sizes", self.STORE)
            with side_column:
                if chosen is None:
                    usual = summary["per_size"][0]
                    for row in summary["per_size"]:
                        if row["baskets"] > usual["baskets"]:
                            usual = row
                    st.html(self._panel(
                        "Average basket", str(summary["average"]),
                        "different items", [
                            ("Most common", self._size(usual["size"]) + " · "
                             + self._visualisation_service.share_text(
                                 usual["share"])),
                            ("Smallest", self._size(summary["smallest"])),
                            ("Largest", self._size(summary["largest"]))],
                        ["A basket's size is how many different items it "
                         "holds."], "Click a bar to see that size."))
                else:
                    size = int(chosen)
                    st.html(self._size_profile(size, summary, basket_filter))
                    self._filter_button(str(size) + "-item baskets",
                                        smallest_basket=size,
                                        largest_basket=size)
            self._table(table)

    def _size_profile(self, size, summary, basket_filter):
        """Return the side panel for one basket size."""
        row = [entry for entry in summary["per_size"]
               if entry["size"] == size][0]
        ordered = sorted([entry["baskets"] for entry in summary["per_size"]],
                         reverse=True)
        with_size = self._with(basket_filter, smallest_basket=size,
                               largest_basket=size)
        theirs = self._basket_analytics.filter_totals(with_size)
        common = []
        for entry in self._algorithm_service.all_items(with_size)[:3]:
            common.append(self._name(entry["item"]) + " "
                          + self._number(entry["baskets"]))
        return self._panel(
            self._size(size), self._number(row["baskets"]),
            "baskets, " + self._visualisation_service.share_text(row["share"])
            + " of " + self._the_baskets(basket_filter), [
                ("Members with a basket this size",
                 self._number(theirs["members"])),
                ("Items bought in them", self._number(theirs["records"])),
                ("Rank", str(ordered.index(row["baskets"]) + 1) + " of "
                 + str(len(ordered)))],
            ["Most common items in them: " + ", ".join(common) + "."],
            "Click the bar again to go back.")

    # The Activity tab

    def _activity_tab(self, basket_filter, totals):
        """Show baskets per month, the years side by side, and baskets
        per day."""
        months = self._basket_analytics.activity(basket_filter,
                                                 BasketAnalytics.MONTH)
        item = basket_filter.item
        with st.container(border=True, key="bi-box-activity-months"):
            title = "Baskets per month"
            if item is not None:
                title = "Baskets that contain " + item + " per month"
            controls = self._box_head("activity-months", "Activity", title)
            table = []
            for row in months:
                table.append({"Month": row["month"],
                              "Baskets": row["baskets"]})
            with controls[1]:
                self._download_button(table, "baskets per month", True,
                                      "CSV")
            chosen = self._chosen("months", [row["month"] for row in months],
                                  self.STORE)
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(self._visualisation_service
                                .overview_months_chart(months, chosen),
                                "months", self.STORE)
            with side_column:
                st.html(self._months_side(months, chosen, basket_filter))
                if chosen is not None:
                    self._filter_button(
                        self._when(chosen), month=int(chosen[5:7]),
                        year=int(chosen[:4]))
            self._table(table)

        comparison = self._basket_analytics.compare_years(basket_filter)
        with st.container(border=True, key="bi-box-activity-years"):
            controls = self._box_head("activity-years", "Activity",
                                      "Compare years")
            years = comparison["years"]
            table = []
            download = []
            for row in comparison["months"]:
                line = {"Month": row["month"]}
                # A month with no baskets in a year is an empty cell on
                # screen and an empty field in the file. (A missing number
                # would turn the file's column into decimals, 1.0 for 1.)
                saved = {"Month": row["month"]}
                for year in years:
                    line[year] = row["baskets"].get(year)
                    saved[year] = row["baskets"].get(year, "")
                change = self._visualisation_service.change_text(
                    row["change"])
                line["Change"] = change
                saved["Change"] = change
                table.append(line)
                download.append(saved)
            with controls[1]:
                self._download_button(download, "years compared", True,
                                      "CSV")
            if len(years) < 2:
                st.info("Only " + years[0] + " is in these baskets, so there "
                        "is nothing to compare.")
            else:
                chart_column, side_column = self._chart_and_side()
                with chart_column:
                    self._show_chart(self._visualisation_service
                                     .overview_years_chart(comparison))
                side_column.html(self._years_side(comparison))
            self._table(table)

        days = self._basket_analytics.activity(basket_filter,
                                               BasketAnalytics.DAY)
        with st.container(border=True, key="bi-box-activity-days"):
            controls = self._box_head("activity-days", "Activity",
                                      "Baskets per day")
            table = []
            for row in days:
                table.append({"Date": row["date"], "Baskets": row["baskets"]})
            with controls[1]:
                self._download_button(table, "baskets per day", True, "CSV")
            busiest = days[0]
            quietest = days[0]
            for row in days:
                if row["baskets"] > busiest["baskets"]:
                    busiest = row
                if row["baskets"] < quietest["baskets"]:
                    quietest = row
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._show_chart(self._visualisation_service.activity_chart(
                    days, BasketAnalytics.DAY))
            side_column.html(self._panel(
                "Days with baskets", self._number(len(days)),
                "days", [
                    ("Busiest", self._when(busiest["date"]) + " · "
                     + self._number(busiest["baskets"])),
                    ("Quietest", self._when(quietest["date"]) + " · "
                     + self._number(quietest["baskets"]))],
                ["Days with no basket are not listed."],
                "Scroll to zoom, drag to move, double-click to reset."))

    def _months_side(self, months, chosen, basket_filter):
        """Return the side panel for baskets per month: the months
        overall, or the chosen month. Months with no basket are left out
        of the average."""
        filled = [row for row in months if row["baskets"] > 0]
        total = 0
        for row in filled:
            total = total + row["baskets"]
        average = round(total / len(filled))
        if chosen is None:
            busiest = filled[0]
            quietest = filled[0]
            for row in filled:
                if row["baskets"] > busiest["baskets"]:
                    busiest = row
                if row["baskets"] < quietest["baskets"]:
                    quietest = row
            return self._panel(
                "Monthly average", self._number(average), "baskets a month", [
                    ("Busiest", self._when(busiest["month"]) + " · "
                     + self._number(busiest["baskets"])),
                    ("Quietest", self._when(quietest["month"]) + " · "
                     + self._number(quietest["baskets"]))],
                [], "Click a bar to see that month.")
        baskets = 0
        for row in months:
            if row["month"] == chosen:
                baskets = row["baskets"]
        if baskets == 0:
            return self._panel(self._when(chosen), "0", "baskets", [], [],
                               "Click the bar again to go back.")
        ordered = sorted([row["baskets"] for row in filled], reverse=True)
        with_month = self._with(basket_filter, month=int(chosen[5:7]),
                                year=int(chosen[:4]))
        theirs = self._basket_analytics.filter_totals(with_month)
        rows = [("Rank", str(ordered.index(baskets) + 1) + " of "
                 + str(len(filled))),
                ("Members who shopped", self._number(theirs["members"])),
                ("Items bought", self._number(theirs["records"]))]
        for row in filled:
            if row["month"][5:] == chosen[5:] and row["month"] != chosen:
                difference = baskets - row["baskets"]
                sign = "+"
                if difference < 0:
                    sign = "−"
                rows.append(("Against " + self._when(row["month"]),
                             sign + self._number(abs(difference))))
        top = []
        for entry in self._algorithm_service.all_items(with_month)[:3]:
            top.append(self._name(entry["item"]) + " "
                       + self._number(entry["baskets"]))
        return self._panel(
            self._when(chosen), self._number(baskets),
            "baskets, " + self._against(baskets - average)
            + " the monthly average of " + self._number(average), rows,
            ["Top items: " + ", ".join(top) + "."],
            "Click the bar again to go back.")

    def _years_side(self, comparison):
        """Return the side panel for the years compared."""
        years = comparison["years"]
        first = years[0]
        last = years[-1]
        totals = comparison["totals"]
        down = 0
        both = 0
        for row in comparison["months"]:
            if row["change"] is not None:
                both = both + 1
                if row["change"] < 0:
                    down = down + 1
        rows = []
        for year in years:
            rows.append((year, self._number(totals[year]) + " baskets"))
        return self._panel(
            last + " against " + first,
            self._basket_analytics.percent_change_text(totals[first],
                                                       totals[last]),
            "baskets", rows,
            [last + " had fewer baskets in " + str(down) + " of the "
             + self._count(both, "month") + " with a figure for both years."],
            first + " is drawn in green and " + last + " in amber.")

    # Shared pieces of the page

    def _rows_control(self, key, available):
        """Show Rows to show (typed, or stepped with − and +) with an
        "All n" button, and return the number chosen. It goes up to every
        row there is (build note 13; the old page stopped at 20)."""
        start = min(self._settings.starting_rows, available)
        if key in st.session_state and st.session_state[key] > available:
            # Fewer rows than before, after a filter: the box would refuse
            # its own number.
            st.session_state[key] = available
        # One cream pill: Rows to show − n + and All n (the mockup).
        with st.container(horizontal=True, vertical_alignment="center",
                          key="bi-rows-" + key, gap="small"):
            rows = st.number_input("Rows to show", min_value=1,
                                   max_value=available, value=start, step=1,
                                   key=key, width=200)
            st.button("All " + self._number(available), key=key + "_all",
                      on_click=self._set_rows, args=(key, available),
                      type="tertiary")
        return rows

    def _set_rows(self, key, rows):
        """Set a Rows to show box (the "All n" button's callback)."""
        st.session_state[key] = rows

    def _range_control(self):
        """Show "Bought in [ ] to [ ] baskets" with a Clear button while a
        range is set. The two boxes are the same items_fewest and
        items_most as before, checked by InputValidator."""
        # One cream pill that reads as a sentence (build note 13).
        with st.container(horizontal=True, vertical_alignment="center",
                          key="bi-range", gap="small"):
            st.number_input("Bought in", value=None, min_value=1, step=1,
                            placeholder="Any", key="items_fewest",
                            width=130)
            st.number_input("to", value=None, min_value=1, step=1,
                            placeholder="Any", key="items_most", width=80)
            st.html('<span class="bi-range-end">baskets</span>')
            if (st.session_state.get("items_fewest") is not None
                    or st.session_state.get("items_most") is not None):
                st.button("Clear", key="items_range_clear",
                          icon=":material/close:",
                          on_click=self._clear_range, type="tertiary")

    def _clear_range(self):
        """Empty both range boxes (the Clear button's callback)."""
        st.session_state["items_fewest"] = None
        st.session_state["items_most"] = None

    def _filter_button(self, what, **changes):
        """Show the green "Filter the page by ..." button under a chosen
        bar's description. Pressing it adds the choice to the filters
        already set and the whole page follows."""
        if st.button("Filter the page by " + what, type="primary",
                     key="filter_by_" + what, width="stretch"):
            st.session_state["filter"] = self._with(
                st.session_state["filter"], **changes)
            st.session_state["statistics_chosen"].clear()
            # The Filters bar's fields start again from the new filter,
            # and the Records table starts with no basket selected.
            st.session_state["click_version"] += 1
            st.session_state["filters_version"] += 1
            st.session_state["table_version"] += 1
            st.rerun()

    def _with(self, basket_filter, **changes):
        """Return a copy of basket_filter with some choices changed."""
        choices = {
            "member_number": basket_filter.member_number,
            "item": basket_filter.item,
            "date_from": basket_filter.date_from,
            "date_to": basket_filter.date_to,
            "month": basket_filter.month,
            "year": basket_filter.year,
            "smallest_basket": basket_filter.smallest_basket,
            "largest_basket": basket_filter.largest_basket,
        }
        for name in changes:
            choices[name] = changes[name]
        return Filter(**choices)

    # Columns whose numbers are names, not amounts: shown without commas.
    NAME_COLUMNS = ["Member", "Different items"]

    def _table(self, table):
        """Show a table under its chart as the mockup draws it: a plain
        table on the white section, grey headings over a line, numbers
        on the right with commas, every line and no inner scrolling. A
        long one is split into two halves side by side. The CSV button
        above it saves the same rows."""
        if len(table) == 0:
            return
        if len(table) <= self.HALF:
            st.html('<div class="bi-tablebox">' + self._html_table(table)
                    + '</div>')
            return
        middle = (len(table) + 1) // 2
        st.html('<div class="bi-tablebox"><div class="bi-halves">'
                + self._html_table(table[:middle])
                + self._html_table(table[middle:]) + '</div></div>')

    def _html_table(self, rows):
        """Return rows as an HTML table, every value escaped."""
        headings = list(rows[0])
        right = []
        for heading in headings:
            value = rows[0][heading]
            right.append(isinstance(value, (int, float))
                         or (isinstance(value, str) and value.endswith("%")))
        shown = '<table class="bi-table"><tr>'
        for number in range(len(headings)):
            shown = (shown + '<th' + (' class="n"' if right[number] else '')
                     + '>' + self._name(headings[number]) + '</th>')
        shown = shown + '</tr>'
        for row in rows:
            shown = shown + '<tr>'
            for number in range(len(headings)):
                value = row[headings[number]]
                if value is None:
                    text = ""
                elif (isinstance(value, int)
                      and headings[number] not in self.NAME_COLUMNS):
                    text = self._number(value)
                else:
                    text = self._name(str(value))
                shown = (shown + '<td' + (' class="n"' if right[number]
                                          else '') + '>' + text + '</td>')
            shown = shown + '</tr>'
        return shown + '</table>'

    def _what(self, basket_filter):
        """Return the filters in words, as the context line and titles
        use them, such as "that contain whole milk, from May 2014"."""
        parts = []
        if basket_filter.item is not None:
            parts.append("that contain " + basket_filter.item)
        if basket_filter.member_number is not None:
            parts.append("of member " + str(basket_filter.member_number))
        month = basket_filter.month
        year = basket_filter.year
        if month is not None and year is not None:
            parts.append("from " + Filter.MONTHS[month - 1] + " "
                         + str(year))
        elif month is not None:
            parts.append("from " + Filter.MONTHS[month - 1])
        elif year is not None:
            parts.append("from " + str(year))
        if basket_filter.date_from is not None:
            parts.append("from " + basket_filter.date_from)
        if basket_filter.date_to is not None:
            parts.append("up to " + basket_filter.date_to)
        smallest = basket_filter.smallest_basket
        largest = basket_filter.largest_basket
        if smallest is not None and smallest == largest:
            parts.append("with " + self._size(smallest))
        elif smallest is not None and largest is not None:
            parts.append("with " + str(smallest) + " to " + str(largest)
                         + " items")
        elif smallest is not None:
            parts.append("with " + str(smallest) + " or more items")
        elif largest is not None:
            parts.append("with " + str(largest) + " or fewer items")
        return ", ".join(parts)

    def _the_baskets(self, basket_filter):
        """Return "all baskets", or "these baskets" when a filter is on."""
        if basket_filter.is_empty():
            return "all baskets"
        return "these baskets"

    def _against(self, difference):
        """Return how far a count is from the average in words."""
        if difference == 0:
            return "level with"
        if difference > 0:
            return self._number(difference) + " above"
        return self._number(-difference) + " below"

    def _when(self, text):
        """Return a month or date in words, such as "May 2014" or
        "10 January 2015"."""
        if len(text) == 7:
            return Filter.MONTHS[int(text[5:7]) - 1] + " " + text[:4]
        # The day of the month without a leading 0, such as "1", not "01".
        return (str(int(text[8:10])) + " "
                + Filter.MONTHS[int(text[5:7]) - 1] + " " + text[:4])

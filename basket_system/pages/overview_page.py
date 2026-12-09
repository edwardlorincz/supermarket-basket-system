"""The Overview page: six key findings, the five totals, and a section
behind each finding with its chart and a side panel.

Redesigned in build log entry 251 from the agreed mockup (layout 8,
build notes 1 to 17): the six cards at the top are the six findings
ReportExporter.key_findings gives, so the "Key findings CSV" button in
the header downloads what the cards say. Every number and sentence is
worked out from the baskets loaded, never typed in, so the page still
reads correctly after another file is loaded (build note 17).

In each section a bar can be clicked: it stays in full colour, the rest
fade, and the side panel describes it; clicking it again goes back to
the whole picture. The cards, side panels and the strongest link
drawing are small pieces of HTML; HTML and CSS are beyond the lecture
materials and part of the Streamlit exception.
"""

import base64
import html
import math

import streamlit as st

from basket_system.activity_logger import ActivityLogger, ActivityLoggerError
from basket_system.algorithm_service import AlgorithmServiceError
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import (
    BasketRepository,
    BasketRepositoryError,
)
from basket_system.database_manager import DatabaseManagerError
from basket_system.filter import Filter
from basket_system.pages.page import Page
from basket_system.report_exporter import CsvFormat
from basket_system.visualisation_service import VisualisationService


class OverviewPage(Page):
    """The first page: the headline findings and what lies behind them."""

    def __init__(self, activity_logger, report_exporter, basket_analytics,
                 algorithm_service, visualisation_service):
        """Remember the objects this page asks."""
        super().__init__(activity_logger, report_exporter)
        self._basket_analytics = basket_analytics
        self._algorithm_service = algorithm_service
        self._visualisation_service = visualisation_service

    TITLE = "Overview"

    # The longest list a section can show (InputValidator's limit), and
    # how many rows the two lists start with (build note 2).
    MOST_ROWS = 20
    PURCHASED_ROWS = 10
    REPEATED_ROWS = 6

    # A link resting on fewer baskets than this is called a lead, not a
    # rule (build note 10).
    FEW_BASKETS = 10

    # The activity log's names for a change to the baskets; the newest
    # one tells the page its kept figures may be old (see _facts).
    CHANGES = [
        BasketRepository.BASKET_ADDED, BasketRepository.BASKET_UPDATED,
        BasketRepository.BASKET_DELETED, ActivityLogger.DATASET_LOADED,
        ActivityLogger.DATABASE_RESET,
    ]

    # Small whole numbers in words, as the mockup writes them ("two in
    # every three", "hold exactly two items").
    WORDS = ["zero", "one", "two", "three", "four", "five", "six",
             "seven", "eight", "nine", "ten"]

    # The (?) hints on the two counts of records.
    RECORDS_HINT = ("Every item bought, counting a repeat in the same "
                    "basket again. Matches the rows in the dataset file.")

    BASKET_LINES_HINT = ("One line per item in a basket. A repeated item "
                         "is one line with a quantity.")

    # Each finding's section, in the order of the cards: its name on the
    # page (for the card's link) and its small grey label.
    SECTIONS = [
        ("most", "Most purchased"),
        ("busy", "Busiest month"),
        ("yoy", "Year on year"),
        ("size", "Usual basket"),
        ("link", "Strongest link"),
        ("repeat", "Most repeated"),
    ]

    def draw(self):
        """Show the six findings, the five totals and a section for each
        finding, from every basket."""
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
                st.title(self._page_title("Overview"))
                st.info("There are no baskets in the database yet. The "
                        "Dataset page can load them.")
                return
            facts = self._facts(everything, totals)
        except (BasketRepositoryError, DatabaseManagerError,
                AlgorithmServiceError) as error:
            st.title(self._page_title("Overview"))
            st.error(self._plain(str(error)))
            return

        title_column, button_column = st.columns(
            [3, 1], vertical_alignment="center")
        title_column.title(self._page_title("Overview"))
        with button_column.container(key="bi-header-action"):
            self._findings_button(facts["findings"])
        st.html(self._cards(facts))
        self._totals(totals)
        self._most_purchased(facts)
        self._busiest_month(facts)
        self._year_on_year(facts)
        self._usual_basket(facts)
        self._strongest_link(facts)
        self._most_repeated(facts)

    # Gathering the figures

    def _facts(self, everything, totals):
        """Return everything the page shows.

        Reading it all takes about a second, mostly building the item
        graph for the strongest link, so it is kept between redraws: a
        click on a bar only redraws the page. It is read again when the
        totals change or the activity log has a newer change to the
        baskets (an add, update, delete, load or reset), so the page
        never shows old figures.
        """
        latest = None
        try:
            latest = self._activity_logger.last_time(self.CHANGES)
        except ActivityLoggerError:
            # Without the log, the totals alone decide.
            latest = None
        fingerprint = (tuple(totals.values()), latest)
        kept = st.session_state.get("overview_facts")
        if kept is not None and kept[0] == fingerprint:
            return kept[1]
        facts = self._read_facts(everything, totals)
        st.session_state["overview_facts"] = (fingerprint, facts)
        return facts

    def _read_facts(self, everything, totals):
        """Read everything the page shows from the database."""
        return {
            "totals": totals,
            "items": self._algorithm_service.all_items(everything),
            "months": self._basket_analytics.activity(
                everything, BasketAnalytics.MONTH),
            "comparison": self._basket_analytics.compare_years(everything),
            "sizes": self._basket_analytics.basket_size_summary(everything),
            "busiest": self._report_exporter.busiest_month(),
            "usual": self._report_exporter.usual_basket(),
            "strongest": self._report_exporter.strongest_link(),
            "repeats": self._basket_analytics.repeat_purchases(
                everything, self.MOST_ROWS),
            "findings": self._report_exporter.key_findings(),
        }

    def _findings_button(self, findings):
        """Show the green Key findings CSV button (build note 5): the
        same rows the cards show, as a file. The download is logged."""
        file_name = "key-findings." + CsvFormat.extension
        content = self._report_exporter.export({"Key findings": findings},
                                               CsvFormat())
        if st.download_button(
            "Key findings CSV", content, file_name=file_name,
            mime=CsvFormat.mime_type, icon=":material/download:",
            type="primary", key="download_" + file_name,
        ):
            self._log(ActivityLogger.EXPORTED, file_name)

    # The six cards

    def _cards(self, facts):
        """Return the six finding cards as HTML, three to a row. Each
        links to its section further down."""
        cards = [
            self._most_purchased_card(facts),
            self._busiest_month_card(facts),
            self._year_on_year_card(facts),
            self._usual_basket_card(facts),
            self._strongest_link_card(facts),
            self._most_repeated_card(facts),
        ]
        shown = ""
        for place in range(len(cards)):
            anchor, label = self.SECTIONS[place]
            big, sentence = cards[place]
            shown = shown + (
                '<a class="bi-card" href="#bi-' + anchor + '">'
                '<span class="bi-k">' + label + '</span>'
                '<span class="bi-big">' + big + '</span>'
                '<span class="bi-say">' + sentence + '</span>'
                '<span class="bi-go">See details ↓</span></a>'
            )
        return '<div class="bi-cards">' + shown + '</div>'

    def _most_purchased_card(self, facts):
        """Return the most purchased item's big figure and sentence,
        such as "1 in 6" and "Whole milk is in 2,363 of 14,963
        baskets."."""
        top = facts["items"][0]
        baskets = facts["totals"]["baskets"]
        return ("1 in " + str(round(baskets / top["baskets"])),
                self._name(self._capital(top["item"])) + " is in "
                + self._number(top["baskets"]) + " of "
                + self._number(baskets) + " baskets.")

    def _busiest_month_card(self, facts):
        """Return the busiest month's count and sentence."""
        busiest = facts["busiest"]
        return (self._number(busiest["baskets"]),
                self._word(busiest["baskets"], "basket") + " in "
                + self._report_exporter.month_name(busiest["month"])
                + ", the busiest month in the data.")

    def _year_on_year_card(self, facts):
        """Return the change from the first year to the last, or a note
        that it needs two years of data (build note 17)."""
        comparison = facts["comparison"]
        years = comparison["years"]
        if len(years) < 2:
            return ("–", "Needs two years of data.")
        first = comparison["totals"][years[0]]
        last = comparison["totals"][years[-1]]
        moved = "rose to"
        if last < first:
            moved = "fell to"
        if last == first:
            moved = "stayed at"
        return (self._change(first, last),
                self._number(first) + " baskets in " + years[0] + " "
                + moved + " " + self._number(last) + " in " + years[-1]
                + ".")

    def _usual_basket_card(self, facts):
        """Return the usual basket size and sentence."""
        usual = facts["usual"]
        return (self._size(usual["size"]),
                self._number(usual["baskets"]) + " baskets, "
                + self._fraction(usual["share"]) + ", hold exactly "
                + self._size_words(usual["size"]) + ".")

    def _strongest_link_card(self, facts):
        """Return the strongest link's lift and sentence, or a note
        that no pair is trusted yet."""
        pair = facts["strongest"]
        if pair is None:
            return ("–", "No pair is bought together often enough to "
                         "trust.")
        return (str(pair["lift"]) + "×",
                self._name(self._capital(pair["first"])) + " and "
                + self._name(pair["second"])
                + " go together far more than chance.")

    def _most_repeated_card(self, facts):
        """Return how many members bought the top item again."""
        items = facts["repeats"]["items"]
        if len(items) == 0:
            return ("0", "No member bought the same item twice.")
        top = items[0]
        return (self._number(top["members"]),
                self._word(top["members"], "member") + " bought "
                + self._name(top["item"]) + " again in a later basket.")

    def _totals(self, totals):
        """Show the five totals as tiles."""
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

    # The six sections

    def _most_purchased(self, facts):
        """The most purchased items, with a Rows to show box."""
        with st.container(border=True, key="bi-box-most"):
            controls = self._section_head("most", "Most purchased items")
            with controls[0]:
                rows = st.number_input(
                    "Rows to show", min_value=1, max_value=self.MOST_ROWS,
                    value=self.PURCHASED_ROWS, step=1, key="overview_rows",
                    width=230)
            shown = facts["items"][:rows]
            chart_rows = []
            table = []
            for row in shown:
                share = self._visualisation_service.share_text(row["share"])
                chart_rows.append({"Label": row["item"],
                                   "Baskets": row["baskets"],
                                   "% of baskets": share})
                table.append({"Item": row["item"], "Baskets": row["baskets"],
                              "% of baskets": share})
            with controls[1]:
                self._download_button(table, "most purchased items", False,
                                      "CSV")
            chosen = self._chosen("most", [row["item"] for row in shown])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Baskets", chosen), "most")
            side_column.html(self._most_purchased_side(facts, shown,
                                                       chosen))

    def _most_purchased_side(self, facts, shown, chosen):
        """Return the side panel: the shown items together, or the
        chosen item (build note 9)."""
        totals = facts["totals"]
        top = facts["items"][0]
        if chosen is None:
            names = [row["item"] for row in shown]
            reach = self._basket_analytics.baskets_with_any(Filter(), names)
            heading = "Top " + str(len(shown)) + " most purchased items"
            held = "baskets hold at least one of them"
            if len(shown) == 1:
                heading = "Most purchased item"
                held = "baskets hold it"
            return self._panel(
                heading, self._number(reach),
                held + ", " + self._percent(reach, totals["baskets"])
                + " of all", [],
                ["Only " + self._percent(len(shown), totals["items"], 0)
                 + " of the " + self._number(totals["items"])
                 + " items, yet they reach "
                 + self._fraction(reach * 100 / totals["baskets"])
                 + " baskets. " + self._name(self._capital(top["item"]))
                 + " leads, in about 1 in "
                 + str(round(totals["baskets"] / top["baskets"])) + "."],
                "Click a bar to see that item.")
        place = [row["item"] for row in facts["items"]].index(chosen)
        item = facts["items"][place]
        members = self._basket_analytics.filter_totals(
            Filter(item=chosen))["members"]
        if place > 0:
            above = facts["items"][place - 1]
            gap = (self._number(above["baskets"] - item["baskets"])
                   + " fewer than " + self._name(above["item"]))
        elif len(facts["items"]) > 1:
            below = facts["items"][1]
            gap = (self._number(item["baskets"] - below["baskets"])
                   + " more than " + self._name(below["item"])
                   + ", the next item")
        else:
            gap = "the only item"
        return self._panel(
            self._name(chosen), self._number(item["baskets"]),
            "baskets, about 1 in "
            + str(round(totals["baskets"] / item["baskets"])) + " ("
            + str(item["share"]) + "%)",
            [("Rank", str(place + 1) + " of "
              + self._number(totals["items"])),
             ("Members who bought it", self._number(members) + " ("
              + self._percent(members, totals["members"], 0) + ")")],
            [self._capital(gap) + "."],
            "Click the bar again to go back.")

    def _busiest_month(self, facts):
        """Baskets in every month."""
        months = facts["months"]
        with st.container(border=True, key="bi-box-busy"):
            controls = self._section_head("busy", "Baskets per month")
            table = []
            for row in months:
                table.append({"Month": self._report_exporter.month_name(
                    row["month"]), "Baskets": row["baskets"]})
            with controls[1]:
                self._download_button(table, "baskets per month", False,
                                      "CSV")
            chosen = self._chosen("busy", [row["month"] for row in months])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_months_chart(
                        months, chosen), "busy")
            side_column.html(self._busiest_month_side(facts, chosen))

    def _busiest_month_side(self, facts, chosen):
        """Return the side panel: the months overall, or the chosen
        month. Months with no basket are left out of the average."""
        months = []
        total = 0
        for row in facts["months"]:
            if row["baskets"] > 0:
                months.append(row)
                total = total + row["baskets"]
        average = round(total / len(months))
        name = self._report_exporter.month_name
        if chosen is None:
            busiest = facts["busiest"]
            quietest = months[0]
            for row in months:
                if row["baskets"] < quietest["baskets"]:
                    quietest = row
            rows = [("Busiest", name(busiest["month"]) + " · "
                     + self._number(busiest["baskets"])),
                    ("Quietest", name(quietest["month"]) + " · "
                     + self._number(quietest["baskets"]))]
            for year in facts["comparison"]["years"]:
                in_year = 0
                for row in months:
                    if row["month"].startswith(year):
                        in_year = in_year + 1
                rows.append((year + " average", self._number(round(
                    facts["comparison"]["totals"][year] / in_year))))
            more = round((busiest["baskets"] - quietest["baskets"]) * 100
                         / quietest["baskets"])
            return self._panel(
                "Monthly average", self._number(average), "baskets a month",
                rows, ["The busiest month had " + str(more) + "% more "
                       "baskets than the quietest."],
                "Click a bar to see that month.")
        baskets = 0
        for row in months:
            if row["month"] == chosen:
                baskets = row["baskets"]
        if baskets == 0:
            # A month with no basket: there is nothing more to say.
            return self._panel(name(chosen), "0", "baskets", [], [],
                               "Click the bar again to go back.")
        ordered = sorted([row["baskets"] for row in months], reverse=True)
        members = self._basket_analytics.filter_totals(Filter(
            year=int(chosen[:4]), month=int(chosen[5:7])))["members"]
        notes = []
        for row in months:
            if row["month"][5:] == chosen[5:] and row["month"] != chosen:
                notes.append(self._capital(self._difference(
                    baskets - row["baskets"])) + " than "
                    + name(row["month"]) + ".")
        return self._panel(
            name(chosen), self._number(baskets),
            "baskets, " + self._against(baskets - average)
            + " the monthly average of " + self._number(average),
            [("Rank", str(ordered.index(baskets) + 1) + " of "
              + str(len(months))),
             ("Members who shopped", self._number(members))],
            notes, "Click the bar again to go back.")

    def _year_on_year(self, facts):
        """Each year's baskets month by month, or their totals."""
        comparison = facts["comparison"]
        years = comparison["years"]
        title = "Needs two years of data"
        if len(years) > 1:
            title = self._years_title(comparison)
        with st.container(border=True, key="bi-box-yoy"):
            controls = self._section_head("yoy", title)
            if len(years) < 2:
                st.info("Only one year of baskets is loaded, so there is "
                        "nothing to compare yet.")
                return
            with controls[1]:
                # A radio, not a segmented control: Streamlit's testing
                # tool cannot run a page again with one on it.
                view = st.radio(
                    "Show", ["Lines", "Totals"], horizontal=True,
                    key="overview_year_view", label_visibility="collapsed",
                    width="content")
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                if view == "Totals":
                    self._show_chart(self._visualisation_service
                                     .overview_year_totals_chart(comparison))
                else:
                    self._show_chart(self._visualisation_service
                                     .overview_years_chart(comparison))
            side_column.html(self._year_on_year_side(comparison))

    def _years_title(self, comparison):
        """Return the section's title, such as "2015 ran below 2014 in
        every month", worked out from the months both years have."""
        first = comparison["years"][0]
        last = comparison["years"][-1]
        below = 0
        both = 0
        for row in comparison["months"]:
            if first in row["baskets"] and last in row["baskets"]:
                both = both + 1
                if row["baskets"][last] < row["baskets"][first]:
                    below = below + 1
        if both > 0 and below == both:
            return last + " ran below " + first + " in every month"
        if below == 0:
            return last + " never ran below " + first
        return (last + " ran below " + first + " in " + str(below)
                + " of " + str(both) + " months")

    def _year_on_year_side(self, comparison):
        """Return the side panel: each year's total and the widest gap
        between the first year and the last."""
        first = comparison["years"][0]
        last = comparison["years"][-1]
        rows = []
        colours = VisualisationService.COLOURS
        for year in comparison["years"]:
            colour = colours["earlier_year"]
            if year == first:
                colour = colours["bars"]
            elif year == last:
                colour = colours["second"]
            rows.append(('<b style="color:' + colour + '">— ' + year
                         + '</b>', self._number(
                             comparison["totals"][year]) + " baskets"))
        widest = None
        for row in comparison["months"]:
            if first in row["baskets"] and last in row["baskets"]:
                gap = abs(row["baskets"][last] - row["baskets"][first])
                if widest is None or gap > widest[0]:
                    widest = (gap, row)
        notes = []
        if widest is not None:
            row = widest[1]
            moved = "down to"
            if row["baskets"][last] > row["baskets"][first]:
                moved = "up to"
            notes.append("The widest gap was <b>" + row["month"] + "</b>: "
                         + self._number(row["baskets"][first]) + " "
                         + moved + " " + self._number(row["baskets"][last])
                         + ".")
        return self._panel(
            "Change in baskets",
            self._change(comparison["totals"][first],
                         comparison["totals"][last]),
            last + " against " + first, rows, notes,
            first + " is drawn in green and " + last + " in amber.")

    def _usual_basket(self, facts):
        """How many items a basket holds."""
        sizes = facts["sizes"]
        with st.container(border=True, key="bi-box-size"):
            controls = self._section_head("size",
                                          "How many items a basket holds")
            table = []
            for row in sizes["per_size"]:
                table.append({"Different items": row["size"],
                              "Baskets": row["baskets"],
                              "% of baskets": self._visualisation_service
                              .share_text(row["share"])})
            with controls[1]:
                self._download_button(table, "basket sizes", False, "CSV")
            chosen = self._chosen(
                "size", [str(row["size"]) for row in sizes["per_size"]])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_sizes_chart(
                        sizes["per_size"], chosen), "size")
            side_column.html(self._usual_basket_side(facts, chosen))

    def _usual_basket_side(self, facts, chosen):
        """Return the side panel: the sizes overall, or the chosen size."""
        sizes = facts["sizes"]
        baskets = facts["totals"]["baskets"]
        usual = facts["usual"]
        if chosen is None:
            upto = 0
            for row in sizes["per_size"]:
                if row["size"] <= usual["size"] + 1:
                    upto = upto + row["baskets"]
            return self._panel(
                "Average basket", str(sizes["average"]), "different items", [
                    ("Most common", self._size(usual["size"]) + " · "
                     + str(usual["share"]) + "%"),
                    (self._size(usual["size"] + 1) + " or fewer",
                     self._number(upto) + " · "
                     + self._percent(upto, baskets)),
                    ("Smallest", self._size(sizes["smallest"])),
                    ("Largest", self._size(sizes["largest"]))],
                [], "Click a bar to see that size.")
        size = int(chosen)
        row = None
        upto = 0
        for entry in sizes["per_size"]:
            if entry["size"] == size:
                row = entry
            if entry["size"] <= size:
                upto = upto + entry["baskets"]
        ordered = sorted([entry["baskets"] for entry in sizes["per_size"]],
                         reverse=True)
        lines = size * row["baskets"]
        notes = [self._number(upto) + " baskets ("
                 + self._percent(upto, baskets) + ") hold "
                 + self._size(size) + " or fewer."]
        if size == sizes["largest"]:
            notes = ["The largest basket holds " + self._size(size) + "."]
        return self._panel(
            self._size(size), self._number(row["baskets"]),
            "baskets, " + str(row["share"]) + "% of all", [
                ("Rank", str(ordered.index(row["baskets"]) + 1) + " of "
                 + str(len(ordered)) + " sizes"),
                ("Basket lines in them", self._number(lines) + " ("
                 + self._percent(lines, facts["totals"]["basket_lines"])
                 + ")")],
            notes, "Click the bar again to go back.")

    def _strongest_link(self, facts):
        """The strongest trusted link, drawn as two circles."""
        pair = facts["strongest"]
        title = "No trusted link yet"
        if pair is not None:
            title = self._capital(pair["first"]) + " → " + pair["second"]
        with st.container(border=True, key="bi-box-link"):
            controls = self._section_head("link", title)
            if pair is None:
                st.info("No pair of items is bought together in enough "
                        "baskets to trust a link.")
                return
            with controls[1]:
                self._page_link("Item links", "Open in Item links")
            counts = {}
            for row in facts["items"]:
                counts[row["item"]] = row
            first = counts[pair["first"]]
            second = counts[pair["second"]]
            chart_column, side_column = self._chart_and_side()
            chart_column.html(self._circles(pair, first, second))
            notes = []
            if pair["together"] < self.FEW_BASKETS:
                notes.append("Based on only "
                             + self._word(pair["together"], "basket", True)
                             + ", so treat it as a lead, not a rule.")
            side_column.html(self._panel(
                "Together more than chance", str(pair["lift"]) + "×",
                "more likely than in an average basket", [
                    ("Baskets with " + self._name(pair["first"]),
                     self._number(first["baskets"])),
                    ("…that also hold " + self._name(pair["second"]),
                     self._number(pair["together"]) + " · "
                     + str(pair["confidence first to second"]) + "%"),
                    ("All baskets with " + self._name(pair["second"]),
                     self._number(second["baskets"]) + " · "
                     + str(second["share"]) + "%")],
                notes,
                "Lift: " + str(pair["confidence first to second"]) + "% ÷ "
                + str(second["share"]) + "%. Above 1 means bought together "
                "more than chance."))

    def _circles(self, pair, first, second):
        """Return the two circles as an SVG drawing: each item's circle
        sized by its baskets, overlapping where baskets hold both, and
        every label inside its own part (build note 1)."""
        width = 900
        middle = 130
        big = 115
        # The circles' areas follow the baskets, so their sizes follow
        # the square roots.
        smaller = big * math.sqrt(min(first["baskets"], second["baskets"])
                                  / max(first["baskets"], second["baskets"]))
        left = big
        right = smaller
        if second["baskets"] > first["baskets"]:
            left = smaller
            right = big
        # The overlap is two thirds of the smaller circle's radius wide:
        # room for the number of baskets with both.
        apart = left + right - min(left, right) * 0.66
        left_x = width / 2 - apart / 2
        right_x = width / 2 + apart / 2
        # The middle of each part, and how wide it is, for its label.
        left_only = (left_x - left + right_x - right) / 2
        overlap = (right_x - right + left_x + left) / 2
        right_only = (left_x + left + right_x + right) / 2
        left_room = right_x - right - (left_x - left)
        right_room = right_x + right - (left_x + left)
        drawing = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '
            + str(width) + ' 260" font-family="Helvetica, Arial, '
            'sans-serif">'
            + self._circle(left_x, middle, left,
                           VisualisationService.COLOURS["bars"], 0.85)
            + self._circle(right_x, middle, right,
                           VisualisationService.COLOURS["second"], 0.8)
            + self._circle_label(left_only, middle, pair["first"],
                                 first["baskets"], left_room)
            + self._circle_label(right_only, middle, pair["second"],
                                 second["baskets"], right_room)
            + '<text x="' + str(round(overlap)) + '" y="' + str(middle + 8)
            + '" text-anchor="middle" font-size="24" font-weight="800" '
            'fill="#FFFFFF">' + self._number(pair["together"]) + '</text>'
            '</svg>'
        )
        # st.html does not draw SVG written into the page, so the drawing
        # is given as a picture made from its text (a data URL).
        encoded = base64.b64encode(drawing.encode("utf-8")).decode("ascii")
        return ('<img class="bi-circles" alt="' + self._name(pair["first"])
                + " and " + self._name(pair["second"]) + '" '
                'src="data:image/svg+xml;base64,' + encoded + '">')

    def _circle(self, x, y, radius, colour, opacity):
        """Return one SVG circle."""
        return ('<circle cx="' + str(round(x)) + '" cy="' + str(y)
                + '" r="' + str(round(radius)) + '" fill="' + colour
                + '" opacity="' + str(opacity) + '"/>')

    def _circle_label(self, x, y, item, baskets, room):
        """Return an item's name and baskets, the name shrunk to fit room
        pixels across so a long name stays inside its part."""
        size = min(17, max(9, room * 1.7 / max(len(item), 1)))
        return ('<text x="' + str(round(x)) + '" y="' + str(y - 5)
                + '" text-anchor="middle" font-size="' + str(round(size))
                + '" font-weight="700" fill="#FFFFFF">' + self._name(item)
                + '</text><text x="' + str(round(x)) + '" y="'
                + str(y + 17) + '" text-anchor="middle" font-size="13" '
                'fill="#FFFFFF">' + self._word(baskets, "basket", True)
                + '</text>')

    def _most_repeated(self, facts):
        """What members buy again, with a Rows to show box."""
        repeats = facts["repeats"]
        with st.container(border=True, key="bi-box-repeat"):
            controls = self._section_head("repeat", "What members buy again")
            if len(repeats["items"]) == 0:
                st.info("No member has bought the same item in two "
                        "baskets yet.")
                return
            with controls[0]:
                rows = st.number_input(
                    "Rows to show", min_value=1,
                    max_value=len(repeats["items"]),
                    value=min(self.REPEATED_ROWS, len(repeats["items"])),
                    step=1, key="overview_repeat_rows", width=230)
            shown = repeats["items"][:rows]
            chart_rows = []
            table = []
            for row in shown:
                chart_rows.append({"Label": row["item"],
                                   "Members": row["members"]})
                table.append({"Item": row["item"],
                              "Members who bought it again": row["members"]})
            with controls[1]:
                self._download_button(table, "items bought again", False,
                                      "CSV")
            chosen = self._chosen("repeat", [row["item"] for row in shown])
            chart_column, side_column = self._chart_and_side()
            with chart_column:
                self._clickable(
                    self._visualisation_service.overview_ranking_chart(
                        chart_rows, "Members", chosen), "repeat")
            side_column.html(self._most_repeated_side(facts, shown, chosen))

    def _most_repeated_side(self, facts, shown, chosen):
        """Return the side panel: repeat buyers overall, or the chosen
        item."""
        repeats = facts["repeats"]
        members = repeats["members"]
        if chosen is None:
            highest = None
            lowest = None
            for row in shown:
                buyers = self._basket_analytics.filter_totals(
                    Filter(item=row["item"]))["members"]
                rate = (row["members"] * 100 / buyers, row["item"])
                if highest is None or rate[0] > highest[0]:
                    highest = rate
                if lowest is None or rate[0] < lowest[0]:
                    lowest = rate
            return self._panel(
                "Repeat buyers",
                self._number(repeats["members_with_repeats"]),
                "of " + self._number(members) + " members ("
                + self._percent(repeats["members_with_repeats"], members)
                + ") bought the same item in two or more baskets", [
                    ("Highest return rate", self._name(highest[1]) + " · "
                     + str(round(highest[0], 1)) + "%"),
                    ("Lowest return rate", self._name(lowest[1]) + " · "
                     + str(round(lowest[0], 1)) + "%")],
                ["Return rate is the share of an item's buyers who bought "
                 "it again."],
                "Click a bar to see that item.")
        bought_again = 0
        for row in shown:
            if row["item"] == chosen:
                bought_again = row["members"]
        buyers = self._basket_analytics.filter_totals(
            Filter(item=chosen))["members"]
        most = self._basket_analytics.most_active_members(
            Filter(item=chosen), 1)[0]["baskets"]
        rate = bought_again * 100 / buyers
        return self._panel(
            self._name(chosen), self._number(bought_again),
            self._word(bought_again, "member")
            + " bought it in two or more baskets, "
            + self._percent(bought_again, members) + " of all members", [
                ("Members who bought it", self._number(buyers)),
                ("Came back for it", str(round(rate, 1)) + "% of them"),
                ("Most baskets by one member", self._number(most))],
            ["About 1 in " + str(max(1, round(100 / rate)))
             + " of its buyers bought it again."],
            "Click the bar again to go back.")

    # How a section is laid out

    def _section_head(self, anchor, title):
        """Draw a section's grey label and title, with the name its card
        links to, and return the two columns on the right for its
        controls."""
        label = dict(self.SECTIONS)[anchor]
        head, right = st.columns([3, 2], vertical_alignment="center")
        head.html('<div class="bi-sec-head" id="bi-' + anchor + '">'
                  '<div class="bi-k">' + label + '</div><h2>'
                  + self._name(title) + '</h2></div>')
        # One row of pills at the right end, drawn in the order the
        # section adds them (Rows to show first, then CSV).
        controls = right.container(horizontal=True,
                                   horizontal_alignment="right",
                                   vertical_alignment="center",
                                   key="bi-controls-" + anchor)
        return [controls, controls]

    def _chart_and_side(self):
        """Return the chart's column and the side panel's column."""
        return st.columns([3, 1], gap="large")

    def _chosen(self, chart, labels):
        """Return the label of the bar chosen on chart, or None.

        A click on the chart is applied here, before the chart is drawn,
        so a click redraws the page once: Streamlit keeps the chart's
        last click under its key. Clicking the chosen bar again goes back
        to none. The chart then gets a new key, so the same click is not
        applied twice. A choice no longer on the chart (fewer rows shown,
        or other baskets loaded) is forgotten."""
        versions = st.session_state["overview_versions"]
        key = "overview_" + chart + "_" + str(versions.get(chart, 0))
        if key in st.session_state:
            clicked = st.session_state[key]["selection"].get(
                VisualisationService.CLICK, [])
            if len(clicked) > 0:
                label = str(clicked[0]["Label"])
                chosen_now = st.session_state["overview_chosen"]
                if chosen_now.get(chart) == label:
                    chosen_now[chart] = None
                else:
                    chosen_now[chart] = label
                versions[chart] = versions.get(chart, 0) + 1
        chosen = st.session_state["overview_chosen"].get(chart)
        if chosen not in labels:
            st.session_state["overview_chosen"][chart] = None
            return None
        return chosen

    def _clickable(self, chart, name):
        """Show a chart whose bars can be clicked; the click is applied
        by _chosen on the next run."""
        versions = st.session_state["overview_versions"]
        key = "overview_" + name + "_" + str(versions.get(name, 0))
        st.altair_chart(chart, use_container_width=True, on_select="rerun",
                        key=key)

    def _panel(self, heading, big, after, rows, notes, hint):
        """Return a cream side panel: a heading, one big number and what
        it means, label and value rows, notes and a small grey hint."""
        shown = ('<div class="bi-side"><div class="bi-side-t">' + heading
                 + '</div><span class="bi-n">' + big + '</span>' + after)
        if len(rows) > 0:
            shown = shown + '<hr>'
            for label, value in rows:
                shown = (shown + '<div class="bi-row"><span>' + label
                         + '</span><b>' + value + '</b></div>')
        for note in notes:
            shown = shown + '<hr><p>' + note + '</p>'
        return shown + '<hr><p class="bi-hint">' + hint + '</p></div>'

    # Words and numbers

    def _name(self, text):
        """Return an item name or other text made safe to put in HTML,
        so a name such as "<b>" is shown as written."""
        return html.escape(text)

    def _capital(self, text):
        """Return text with a capital first letter."""
        return text[:1].upper() + text[1:]

    def _word(self, count, word, with_number=False):
        """Return word for count, "basket" or "baskets", with the number
        first when with_number is True."""
        if count != 1:
            word = word + "s"
        if with_number:
            return self._number(count) + " " + word
        return word

    def _size(self, size):
        """Return a basket size as words: "1 item" or "2 items"."""
        if size == 1:
            return "1 item"
        return str(size) + " items"

    def _size_words(self, size):
        """Return a basket size in words: "one item", "two items", or
        the number for sizes above ten."""
        if size == 1:
            return "one item"
        if size <= 10:
            return self.WORDS[size] + " items"
        return str(size) + " items"

    def _fraction(self, share):
        """Return a percentage as a simple fraction in words where one is
        close (within 2 points), such as 66.9 as "two in every three" or
        16.7 as "one in six"; otherwise the percentage itself."""
        for whole in range(2, 11):
            part = round(share * whole / 100)
            if part >= 1 and abs(share - part * 100 / whole) <= 2:
                if part == whole:
                    return "all"
                if part == 1:
                    return "one in " + self.WORDS[whole]
                return (self.WORDS[part] + " in every "
                        + self.WORDS[whole])
        return str(round(share, 1)) + "%"

    def _percent(self, part, whole, places=1):
        """Return part as a percentage of whole, such as "65.4%"."""
        if places == 0:
            return str(round(part * 100 / whole)) + "%"
        return str(round(part * 100 / whole, places)) + "%"

    def _change(self, first, last):
        """Return the change from first to last with its sign, such as
        "−12.5%" (a true minus sign) or "+3.0%"."""
        change = round((last - first) * 100 / first, 1)
        if change > 0:
            return "+" + str(change) + "%"
        if change < 0:
            return "−" + str(abs(change)) + "%"
        return "0.0%"

    def _against(self, difference):
        """Return how far a count is from the average in words."""
        if difference == 0:
            return "level with"
        if difference > 0:
            return self._number(difference) + " above"
        return self._number(-difference) + " below"

    def _difference(self, difference):
        """Return a difference in words: "94 more" or "12 fewer"."""
        if difference >= 0:
            return self._number(difference) + " more"
        return self._number(-difference) + " fewer"

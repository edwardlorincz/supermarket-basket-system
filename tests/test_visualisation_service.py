"""Tests for the VisualisationService class.

Run from the Project folder with:  python -m unittest

Each chart is built without being shown, then its settings are read
back with to_dict(): what is drawn (the mark), which field goes on each
axis, what the hover box shows, the data, the colours, and which charts
can be zoomed or clicked.
"""

import unittest

from basket_system.basket_analytics import BasketAnalytics
from basket_system.visualisation_service import (
    VisualisationService,
    VisualisationServiceError,
)


BLUE = VisualisationService.COLOURS["bars"]
GREY = VisualisationService.COLOURS["average"]


def item_rows(*pairs):
    """Return most_purchased rows for (item, baskets) pairs."""
    rows = []
    for item, baskets in pairs:
        rows.append({"item": item, "baskets": baskets, "share": 10.0,
                     "quantity": baskets + 1})
    return rows


def hover_fields(spec):
    """Return the fields in a chart's hover box, in order."""
    fields = []
    for tip in spec["encoding"]["tooltip"]:
        fields.append(tip["field"])
    return fields


class ChartTestCase(unittest.TestCase):

    def setUp(self):
        self.charts = VisualisationService()

    def spec(self, chart):
        """Return a chart's settings as a dictionary."""
        return chart.to_dict()

    def is_zoomable(self, spec):
        """Return True if the chart can be zoomed (a bound scale)."""
        for param in spec.get("params", []):
            if param.get("bind") == "scales":
                return True
        return False

    def is_clickable(self, spec):
        """Return True if the chart reports a clicked bar."""
        for param in spec.get("params", []):
            if param["name"] == VisualisationService.CLICK:
                return True
        return False


class TestMostPurchasedChart(ChartTestCase):

    def test_sideways_blue_bars_first_row_at_the_top(self):
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("whole milk", 2363), ("soda", 1453))
        ))
        self.assertEqual(spec["mark"]["type"], "bar")
        self.assertEqual(spec["mark"]["color"], BLUE)
        self.assertEqual(spec["encoding"]["x"]["field"], "Baskets")
        self.assertEqual(spec["encoding"]["y"]["field"], "Item")
        # No sorting: the rows' own order, most first, top down.
        self.assertEqual(spec["encoding"]["y"]["sort"], None)
        self.assertEqual(spec["data"]["values"][0]["Item"], "whole milk")

    def test_hover_shows_baskets_share_and_quantity(self):
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 1453))
        ))
        self.assertEqual(hover_fields(spec), [
            "Item", "Baskets", "% of baskets", "Quantity bought",
        ])
        self.assertEqual(spec["data"]["values"][0], {
            "Item": "soda", "Baskets": 1453, "% of baskets": "10.0%",
            "Quantity bought": 1454,
        })

    def test_bars_can_be_clicked_with_a_hand_pointer(self):
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 3))
        ))
        self.assertTrue(self.is_clickable(spec))
        self.assertEqual(spec["params"][0]["select"]["fields"], ["Item"])
        self.assertEqual(spec["mark"]["cursor"], "pointer")

    def test_counts_are_whole_numbers(self):
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 3))
        ))
        axis = spec["encoding"]["x"]["axis"]
        self.assertEqual([axis["format"], axis["tickMinStep"]], ["d", 1])

    # Boundary values for the number of bars: 1 and 20

    def test_one_bar(self):
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 3))
        ))
        self.assertEqual(len(spec["data"]["values"]), 1)

    def test_chart_grows_with_the_number_of_bars(self):
        one = self.spec(self.charts.most_purchased_chart(
            item_rows(("a", 1))
        ))
        pairs = []
        for number in range(20):
            pairs.append(("item " + str(number), 20 - number))
        twenty = self.spec(self.charts.most_purchased_chart(
            item_rows(*pairs)
        ))
        self.assertEqual(len(twenty["data"]["values"]), 20)
        self.assertTrue(twenty["height"] > one["height"])


class TestMostActiveMembersChart(ChartTestCase):

    def test_members_by_number_clickable(self):
        spec = self.spec(self.charts.most_active_members_chart([
            {"member_number": 3737, "baskets": 11, "items_bought": 33},
        ]))
        self.assertEqual(spec["encoding"]["y"]["field"], "Member")
        self.assertEqual(spec["data"]["values"][0], {
            "Member": "3737", "Baskets": 11, "Items bought": 33,
        })
        self.assertEqual(hover_fields(spec),
                         ["Member", "Baskets", "Items bought"])
        self.assertTrue(self.is_clickable(spec))


class TestUprightBarCharts(ChartTestCase):

    def test_basket_sizes(self):
        spec = self.spec(self.charts.basket_sizes_chart([
            {"size": 1, "baskets": 205, "share": 1.4},
            {"size": 2, "baskets": 10012, "share": 66.9},
        ]))
        self.assertEqual(spec["encoding"]["x"]["field"], "Different items")
        self.assertEqual(spec["encoding"]["y"]["field"], "Baskets")
        self.assertEqual(hover_fields(spec),
                         ["Different items", "Baskets", "% of baskets"])
        self.assertEqual(spec["data"]["values"][1]["% of baskets"],
                         "66.9%")
        self.assertFalse(self.is_clickable(spec))

    def test_baskets_per_member(self):
        spec = self.spec(self.charts.baskets_per_member_chart([
            {"baskets": 3, "members": 811, "share": 20.8},
        ]))
        self.assertEqual(spec["encoding"]["x"]["field"],
                         "Baskets per member")
        self.assertEqual(spec["encoding"]["y"]["field"], "Members")
        self.assertEqual(hover_fields(spec),
                         ["Baskets per member", "Members", "% of members"])


class TestActivityCharts(ChartTestCase):

    MONTHS = [
        {"month": "2014-12", "baskets": 1},
        {"month": "2015-01", "baskets": 0},
        {"month": "2015-02", "baskets": 5},
    ]

    def lines(self, spec):
        """Return each line's baskets, by the line's name."""
        found = {}
        for row in spec["data"]["values"]:
            if row["Line"] not in found:
                found[row["Line"]] = []
            found[row["Line"]].append(row["Baskets"])
        return found

    def test_month_line_and_average_line(self):
        spec = self.spec(self.charts.activity_chart(
            self.MONTHS, BasketAnalytics.MONTH
        ))
        self.assertEqual(spec["mark"]["type"], "line")
        # Every month, the 0 month included; the average is flat at 2.
        self.assertEqual(self.lines(spec), {
            "Baskets": [1, 0, 5], "Average per month": [2.0, 2.0, 2.0],
        })
        self.assertEqual(spec["encoding"]["color"]["scale"]["range"],
                         [BLUE, GREY])

    def test_month_hover_shows_the_difference_from_the_average(self):
        spec = self.spec(self.charts.activity_chart(
            self.MONTHS, BasketAnalytics.MONTH
        ))
        self.assertEqual(hover_fields(spec), [
            "Month", "Line", "Baskets", "Against the average",
        ])
        differences = []
        for row in spec["data"]["values"]:
            if row["Line"] == "Baskets":
                differences.append(row["Against the average"])
        self.assertEqual(differences, ["-1.0", "-2.0", "+3.0"])

    def test_day_bars_at_their_dates_and_zoomable(self):
        spec = self.spec(self.charts.activity_chart([
            {"date": "2014-12-31", "baskets": 1},
            {"date": "2015-01-10", "baskets": 2},
        ], BasketAnalytics.DAY))
        self.assertEqual(spec["mark"]["type"], "bar")
        self.assertEqual(spec["encoding"]["x"]["timeUnit"], "yearmonthdate")
        self.assertEqual(spec["encoding"]["x"]["type"], "temporal")
        self.assertEqual(len(spec["data"]["values"]), 2)
        self.assertTrue(self.is_zoomable(spec))

    def test_only_the_day_chart_can_be_zoomed(self):
        month = self.spec(self.charts.activity_chart(
            self.MONTHS, BasketAnalytics.MONTH
        ))
        ranking = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 3))
        ))
        self.assertFalse(self.is_zoomable(month))
        self.assertFalse(self.is_zoomable(ranking))

    def test_unknown_period_is_refused(self):
        with self.assertRaises(VisualisationServiceError) as caught:
            self.charts.activity_chart([], "week")
        self.assertTrue('"week"' in str(caught.exception))


class TestCompareYearsChart(ChartTestCase):

    COMPARISON = {
        "years": ["2014", "2015"],
        "totals": {"2014": 2, "2015": 1},
        "months": [
            {"month": "March", "baskets": {"2014": 2, "2015": 1},
             "change": -50.0},
            {"month": "December", "baskets": {"2014": 1}, "change": None},
        ],
    }

    def test_one_line_per_year_latest_in_blue(self):
        spec = self.spec(self.charts.compare_years_chart(self.COMPARISON))
        line = spec["layer"][0]
        self.assertEqual(line["mark"]["type"], "line")
        self.assertEqual(line["encoding"]["color"]["scale"]["range"],
                         [GREY, BLUE])
        # A year with no figure for a month has no point there.
        self.assertEqual(len(line["data"]["values"]), 3)

    def test_hover_column_shows_each_year_and_the_change(self):
        spec = self.spec(self.charts.compare_years_chart(self.COMPARISON))
        column = spec["layer"][1]
        self.assertEqual(column["mark"]["opacity"], 0)
        self.assertEqual(hover_fields(column),
                         ["Month", "In 2014", "In 2015", "Change"])
        self.assertEqual(column["data"]["values"][0], {
            "Month": "March", "In 2014": 2, "In 2015": 1,
            "Change": "-50.0%",
        })
        self.assertEqual(column["data"]["values"][1]["Change"], "")

    def test_one_year_is_blue(self):
        spec = self.spec(self.charts.compare_years_chart({
            "years": ["2015"], "totals": {"2015": 1},
            "months": [{"month": "March", "baskets": {"2015": 1},
                        "change": None}],
        }))
        self.assertEqual(
            spec["layer"][0]["encoding"]["color"]["scale"]["range"], [BLUE]
        )


class TestRelatedItemsChartSteps(ChartTestCase):
    """Every step of the search gets its own ring (build log entry
    218)."""

    def test_a_third_step_is_drawn_on_a_third_ring(self):
        related = [
            {"item": "b", "step": 1, "through": "a", "lift": 2.0},
            {"item": "c", "step": 2, "through": "b", "lift": 2.0},
            {"item": "d", "step": 3, "through": "c", "lift": 2.0},
        ]
        spec = self.spec(self.charts.related_items_chart("a", related))
        dots = spec["layer"][1]["data"]["values"]
        places = {}
        for dot in dots:
            places[dot["Item"]] = (dot["x"], dot["y"])
        self.assertEqual(places["b"], (1.0, 0.0))
        self.assertEqual(places["c"], (2.0, 0.0))
        self.assertEqual(places["d"], (3.0, 0.0))
        lines = spec["layer"][0]["data"]["values"]
        self.assertEqual(len(lines), 3)
        domain = spec["layer"][1]["encoding"]["x"]["scale"]["domain"]
        self.assertEqual(domain, [-3.5, 3.5])


class TestRelatedItemsChart(ChartTestCase):

    # From apple: yogurt and kiwi at step 1, dates at step 2 through
    # yogurt (as AlgorithmService gives them, strongest first).
    RELATED = [
        {"item": "yogurt", "step": 1, "through": "apple", "lift": 1.56},
        {"item": "kiwi", "step": 1, "through": "apple", "lift": 1.24},
        {"item": "dates", "step": 2, "through": "yogurt", "lift": 1.56},
    ]

    def layers(self):
        """Return the chart's lines, dots and labels layers."""
        spec = self.spec(self.charts.related_items_chart("apple",
                                                         self.RELATED))
        return spec["layer"][0], spec["layer"][1], spec["layer"][2]

    def places(self):
        """Return each dot's (x, y), by item."""
        found = {}
        for dot in self.layers()[1]["data"]["values"]:
            found[dot["Item"]] = (dot["x"], dot["y"])
        return found

    def test_chosen_item_in_the_middle(self):
        self.assertEqual(self.places()["apple"], (0.0, 0.0))

    def test_step_1_on_the_inner_ring_step_2_on_the_outer(self):
        places = self.places()
        # Two step-1 items are half a circle apart, at radius 1; the one
        # step-2 item is at radius 2.
        self.assertEqual(places["yogurt"], (1.0, 0.0))
        self.assertEqual(places["kiwi"], (-1.0, 0.0))
        self.assertEqual(places["dates"], (2.0, 0.0))

    def test_a_line_from_each_item_to_the_one_it_came_through(self):
        lines = self.layers()[0]["data"]["values"]
        self.assertEqual(lines, [
            {"x": 0.0, "y": 0.0, "x2": 1.0, "y2": 0.0, "Lift": 1.56},
            {"x": 0.0, "y": 0.0, "x2": -1.0, "y2": 0.0, "Lift": 1.24},
            {"x": 1.0, "y": 0.0, "x2": 2.0, "y2": 0.0, "Lift": 1.56},
        ])

    def test_dots_hover_with_the_middle_marked(self):
        spec = self.spec(self.charts.related_items_chart("apple",
                                                         self.RELATED))
        dots = spec["layer"][1]
        self.assertEqual(hover_fields(dots),
                         ["Item", "Step", "Linked through", "Lift"])
        middle = dots["data"]["values"][0]
        self.assertEqual([middle["Item"], middle["Step"]],
                         ["apple", "Chosen item"])

    def test_long_names_are_cut_short_on_the_label_only(self):
        spec = self.spec(self.charts.related_items_chart(
            "packaged fruit/vegetables", []
        ))
        dot = spec["layer"][1]["data"]["values"][0]
        self.assertEqual(dot["Label"], "packaged fruit…")
        self.assertEqual(dot["Item"], "packaged fruit/vegetables")

    def test_rings_are_square_so_they_stay_round(self):
        spec = self.spec(self.charts.related_items_chart("apple",
                                                         self.RELATED))
        self.assertEqual(spec["width"], spec["height"])

    def test_rings_menu_is_trimmed(self):
        spec = self.spec(self.charts.related_items_chart("apple",
                                                         self.RELATED))
        self.assertEqual(spec["usermeta"], VisualisationService.MENU)


class TestEveryChart(ChartTestCase):

    def every_chart(self):
        """Return the settings of one chart of each kind."""
        return [
            self.spec(self.charts.most_purchased_chart(
                item_rows(("soda", 3)))),
            self.spec(self.charts.most_active_members_chart([
                {"member_number": 3737, "baskets": 1, "items_bought": 1}])),
            self.spec(self.charts.basket_sizes_chart([
                {"size": 1, "baskets": 1, "share": 100.0}])),
            self.spec(self.charts.baskets_per_member_chart([
                {"baskets": 1, "members": 1, "share": 100.0}])),
            self.spec(self.charts.activity_chart(
                [{"month": "2015-01", "baskets": 1}],
                BasketAnalytics.MONTH)),
            self.spec(self.charts.activity_chart(
                [{"date": "2015-01-01", "baskets": 1}],
                BasketAnalytics.DAY)),
            self.spec(self.charts.compare_years_chart({
                "years": ["2015"], "totals": {"2015": 1},
                "months": [{"month": "January", "baskets": {"2015": 1},
                            "change": None}]})),
        ]

    def test_every_menu_keeps_only_the_save_options(self):
        for spec in self.every_chart():
            self.assertEqual(spec["usermeta"], VisualisationService.MENU)
        actions = VisualisationService.MENU["embedOptions"]["actions"]
        self.assertTrue(actions["export"])
        self.assertFalse(actions["editor"])
        self.assertFalse(actions["source"])
        self.assertFalse(actions["compiled"])

    def test_every_chart_has_a_height(self):
        for spec in self.every_chart():
            self.assertTrue(spec["height"] > 0)


class TestShareText(ChartTestCase):

    def test_a_share_that_rounds_to_0_is_not_shown_as_0(self):
        self.assertEqual(self.charts.share_text(0.0), "under 0.1%")

    def test_other_shares_as_percentages(self):
        self.assertEqual(self.charts.share_text(0.1), "0.1%")
        self.assertEqual(self.charts.share_text(15.8), "15.8%")


class TestChangeText(ChartTestCase):

    def test_a_rise_has_a_plus_sign(self):
        self.assertEqual(self.charts.change_text(4.2), "+4.2%")

    def test_a_fall_and_no_change(self):
        self.assertEqual(self.charts.change_text(-5.8), "-5.8%")
        self.assertEqual(self.charts.change_text(0.0), "0.0%")

    def test_nothing_to_compare_is_empty(self):
        self.assertEqual(self.charts.change_text(None), "")


class TestColours(ChartTestCase):

    def test_charts_leave_the_background_to_the_page(self):
        # See-through, so a chart takes the colour of the box it is in;
        # no colour of its own is set in the chart's config.
        spec = self.spec(self.charts.most_purchased_chart(
            item_rows(("soda", 3))
        ))
        self.assertFalse("background" in spec.get("config", {}))
        self.assertEqual(spec["background"], "transparent")


class TestOverviewCharts(ChartTestCase):
    """The Overview's clickable charts (build log entry 251)."""

    def test_a_chosen_bar_stays_and_the_rest_fade(self):
        spec = self.spec(self.charts.overview_ranking_chart(
            [{"Label": "soda", "Baskets": 3},
             {"Label": "bread", "Baskets": 2}], "Baskets", "bread"))
        values = spec["data"]["values"]
        self.assertEqual([row["Shown"] for row in values],
                         [VisualisationService.FADED, 1])
        # The number is written into the bar's name.
        self.assertEqual(values[0]["Name"], "soda · 3")
        self.assertEqual(spec["params"][0]["name"],
                         VisualisationService.CLICK)

    def test_with_nothing_chosen_every_bar_is_full(self):
        spec = self.spec(self.charts.overview_sizes_chart(
            [{"size": 1, "baskets": 3, "share": 60.0},
             {"size": 2, "baskets": 2, "share": 40.0}]))
        self.assertEqual([row["Shown"] for row in spec["data"]["values"]],
                         [1, 1])
        self.assertEqual([row["Size"] for row in spec["data"]["values"]],
                         ["1 item", "2 items"])

    def test_every_third_month_is_named(self):
        months = [{"month": "2014-0" + str(number), "baskets": number}
                  for number in range(1, 5)]
        spec = self.spec(self.charts.overview_months_chart(months))
        label = spec["encoding"]["x"]["axis"]["labelExpr"]
        self.assertTrue("Jan \\'14" in label)
        self.assertTrue("Apr \\'14" in label)
        self.assertFalse("Feb" in label)

    def test_the_first_year_green_and_the_last_amber(self):
        comparison = {"years": ["2014", "2015"],
                      "totals": {"2014": 5, "2015": 4},
                      "months": [{"month": "May", "change": -20.0,
                                  "baskets": {"2014": 5, "2015": 4}}]}
        for chart in [self.charts.overview_years_chart(comparison),
                      self.charts.overview_year_totals_chart(comparison)]:
            spec = self.spec(chart)
            if "layer" in spec:
                spec = spec["layer"][0]
            self.assertEqual(
                spec["encoding"]["color"]["scale"]["range"],
                [VisualisationService.COLOURS["bars"],
                 VisualisationService.COLOURS["second"]])

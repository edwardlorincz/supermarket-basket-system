"""Tests for the VisualisationService class.

Run from the Project folder with:  python -m unittest

Each chart is drawn without being shown, then its bars, lines and
labels are read back. matplotlib is set to draw off screen ("Agg"), as
Streamlit does, so no window opens while the tests run.
"""

import unittest
from datetime import datetime

import matplotlib

# Chosen before pyplot is first loaded, so no window ever opens.
matplotlib.use("Agg")

import matplotlib.colors
import matplotlib.dates
import matplotlib.pyplot as plt

from basket_system.basket_analytics import BasketAnalytics
from basket_system.visualisation_service import (
    VisualisationService,
    VisualisationServiceError,
)


def item_rows(*pairs):
    """Return most_purchased rows for (item, baskets) pairs."""
    rows = []
    for item, baskets in pairs:
        rows.append({"item": item, "baskets": baskets})
    return rows


class ChartTestCase(unittest.TestCase):
    """Gives each test the service and closes its figures afterwards."""

    def setUp(self):
        self.charts = VisualisationService()

    def tearDown(self):
        plt.close("all")

    def bar_labels(self, figure):
        """Return the sideways bar labels from top to bottom."""
        figure.canvas.draw()
        labels = []
        for label in figure.axes[0].get_yticklabels():
            labels.insert(0, label.get_text())
        return labels

    def bar_lengths(self, figure):
        """Return the sideways bar lengths from top to bottom."""
        lengths = []
        for bar in figure.axes[0].patches:
            lengths.insert(0, bar.get_width())
        return lengths


class TestColours(ChartTestCase):

    def test_charts_use_the_page_colours(self):
        colours = VisualisationService.SCREEN_COLOURS
        self.assertEqual(plt.rcParams["axes.facecolor"],
                         colours["background"])
        self.assertEqual(plt.rcParams["figure.facecolor"],
                         colours["background"])
        self.assertEqual(plt.rcParams["text.color"], colours["text"])

    def test_bars_are_outlined_so_thin_bars_stay_visible(self):
        self.assertTrue(plt.rcParams["patch.force_edgecolor"])
        self.assertEqual(plt.rcParams["patch.edgecolor"],
                         VisualisationService.SCREEN_COLOURS["bars"])

    def test_dates_use_short_labels(self):
        self.assertEqual(plt.rcParams["date.converter"], "concise")

    def test_bars_are_the_accent_blue(self):
        figure = self.charts.most_purchased_chart(item_rows(("soda", 3)))
        self.assertEqual(
            matplotlib.colors.to_hex(figure.axes[0].patches[0]
                                     .get_facecolor()),
            VisualisationService.SCREEN_COLOURS["bars"].lower(),
        )


class TestRankingCharts(ChartTestCase):

    def test_most_purchased_first_row_at_the_top(self):
        figure = self.charts.most_purchased_chart(
            item_rows(("whole milk", 2363), ("other vegetables", 1827),
                      ("rolls/buns", 1646))
        )
        self.assertEqual(self.bar_labels(figure),
                         ["whole milk", "other vegetables", "rolls/buns"])
        self.assertEqual(self.bar_lengths(figure), [2363, 1827, 1646])
        self.assertEqual(figure.axes[0].get_xlabel(), "Baskets")

    def test_members_are_labelled_with_their_number(self):
        figure = self.charts.most_active_members_chart([
            {"member_number": 3737, "baskets": 11, "items_bought": 33},
            {"member_number": 2271, "baskets": 11, "items_bought": 31},
        ])
        self.assertEqual(self.bar_labels(figure),
                         ["Member 3737", "Member 2271"])
        self.assertEqual(self.bar_lengths(figure), [11, 11])

    # Boundary values for the number of bars: 1 and 20

    def test_one_bar(self):
        figure = self.charts.most_purchased_chart(item_rows(("soda", 3)))
        self.assertEqual(len(figure.axes[0].patches), 1)

    def test_twenty_bars(self):
        pairs = []
        for number in range(20):
            pairs.append(("item " + str(number), 100 - number))
        figure = self.charts.most_purchased_chart(item_rows(*pairs))
        self.assertEqual(len(figure.axes[0].patches), 20)
        self.assertEqual(self.bar_labels(figure)[0], "item 0")

    def test_chart_grows_with_the_number_of_bars(self):
        one = self.charts.most_purchased_chart(item_rows(("a", 1)))
        many = []
        for number in range(20):
            many.append(("item " + str(number), 1))
        twenty = self.charts.most_purchased_chart(item_rows(*many))
        self.assertTrue(
            twenty.get_size_inches()[1] > one.get_size_inches()[1]
        )

    def test_the_rows_given_are_not_changed(self):
        rows = item_rows(("whole milk", 2363), ("soda", 1715))
        self.charts.most_purchased_chart(rows)
        self.assertEqual(rows[0]["item"], "whole milk")


class TestBasketSizesChart(ChartTestCase):

    def test_one_upright_bar_per_size(self):
        figure = self.charts.basket_sizes_chart([
            {"size": 1, "baskets": 205},
            {"size": 2, "baskets": 10012},
            {"size": 3, "baskets": 2727},
        ])
        axes = figure.axes[0]
        heights = []
        for bar in axes.patches:
            heights.append(bar.get_height())
        self.assertEqual(heights, [205, 10012, 2727])
        figure.canvas.draw()
        labels = []
        for label in axes.get_xticklabels():
            labels.append(label.get_text())
        self.assertEqual(labels, ["1", "2", "3"])
        self.assertEqual(axes.get_ylabel(), "Baskets")


class TestActivityChart(ChartTestCase):

    def test_month_line_goes_through_every_month(self):
        figure = self.charts.activity_chart([
            {"month": "2014-12", "baskets": 1},
            {"month": "2015-01", "baskets": 0},
            {"month": "2015-02", "baskets": 5},
        ], BasketAnalytics.MONTH)
        line = figure.axes[0].get_lines()[0]
        self.assertEqual(list(line.get_ydata()), [1, 0, 5])

    def test_month_has_a_flat_average_line_and_a_legend(self):
        figure = self.charts.activity_chart([
            {"month": "2014-12", "baskets": 1},
            {"month": "2015-01", "baskets": 0},
            {"month": "2015-02", "baskets": 5},
        ], BasketAnalytics.MONTH)
        average = figure.axes[0].get_lines()[1]
        self.assertEqual(list(average.get_ydata()), [2.0, 2.0])
        legend = []
        for text in figure.axes[0].get_legend().get_texts():
            legend.append(text.get_text())
        self.assertEqual(legend, ["Baskets", "Average per month"])

    def test_one_month(self):
        figure = self.charts.activity_chart(
            [{"month": "2014-12", "baskets": 4}], BasketAnalytics.MONTH
        )
        self.assertEqual(
            list(figure.axes[0].get_lines()[1].get_ydata()), [4.0, 4.0]
        )

    def test_day_bars_sit_at_their_real_dates(self):
        figure = self.charts.activity_chart([
            {"date": "2014-12-31", "baskets": 1},
            {"date": "2015-01-10", "baskets": 2},
        ], BasketAnalytics.DAY)
        bars = figure.axes[0].patches
        self.assertEqual(len(bars), 2)
        centres = []
        for bar in bars:
            centres.append(bar.get_x() + bar.get_width() / 2)
        expected = matplotlib.dates.date2num(
            [datetime(2014, 12, 31), datetime(2015, 1, 10)]
        )
        self.assertEqual(centres, list(expected))
        # Ten days apart: the nine days between have no bar.
        self.assertEqual(centres[1] - centres[0], 10)

    def test_day_view_has_no_average_line(self):
        figure = self.charts.activity_chart(
            [{"date": "2015-01-10", "baskets": 2}], BasketAnalytics.DAY
        )
        self.assertEqual(figure.axes[0].get_lines(), [])

    def test_unknown_period_is_refused(self):
        with self.assertRaises(VisualisationServiceError) as caught:
            self.charts.activity_chart([], "week")
        self.assertTrue('"week"' in str(caught.exception))


class TestWholeNumbers(ChartTestCase):

    def whole(self, ticks):
        """Return True if every tick mark is a whole number."""
        for tick in ticks:
            if tick != int(tick):
                return False
        return True

    def test_few_baskets_count_in_whole_numbers(self):
        figure = self.charts.activity_chart([
            {"date": "2014-04-01", "baskets": 1},
            {"date": "2015-05-01", "baskets": 1},
        ], BasketAnalytics.DAY)
        figure.canvas.draw()
        self.assertTrue(self.whole(figure.axes[0].get_yticks()))

    def test_month_axis_counts_in_whole_numbers(self):
        figure = self.charts.activity_chart([
            {"month": "2014-12", "baskets": 1},
            {"month": "2015-01", "baskets": 2},
        ], BasketAnalytics.MONTH)
        figure.canvas.draw()
        self.assertTrue(self.whole(figure.axes[0].get_yticks()))

    def test_ranking_axis_counts_in_whole_numbers(self):
        figure = self.charts.most_purchased_chart(
            item_rows(("soda", 2), ("eggs", 1))
        )
        figure.canvas.draw()
        self.assertTrue(self.whole(figure.axes[0].get_xticks()))

    def test_basket_sizes_axis_counts_in_whole_numbers(self):
        figure = self.charts.basket_sizes_chart(
            [{"size": 1, "baskets": 1}, {"size": 2, "baskets": 2}]
        )
        figure.canvas.draw()
        self.assertTrue(self.whole(figure.axes[0].get_yticks()))

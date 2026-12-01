"""Drawing the charts on the Statistics page.

The VisualisationService class only draws. Each method is given rows
the page already has (from BasketAnalytics or AlgorithmService) and
returns a matplotlib figure; the page shows it. The class holds no data
and writes no SQL.

The charts use the page's dark colours. A white set for exported charts
is added with the Export page (step 6).
"""

from datetime import datetime

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from basket_system.basket_analytics import BasketAnalytics


class VisualisationServiceError(Exception):
    """Raised when a chart is asked for in a way that cannot work."""


class VisualisationService:
    """Draws the ranking, basket size and activity charts."""

    # The page's colours (see .streamlit/config.toml), kept in one place.
    SCREEN_COLOURS = {
        "background": "#141414",
        "text": "#E6E8EC",
        "grid": "#2C2C2C",
        "bars": "#2F6FED",
        "average": "#9A9A9A",
    }

    # Chart sizes, in inches.
    WIDTH = 7
    HEIGHT = 3.5
    # A ranking chart grows by this much for each bar.
    HEIGHT_PER_BAR = 0.3

    def __init__(self):
        """Set matplotlib to draw in the page's colours."""
        self._colours = self.SCREEN_COLOURS
        plt.rcParams["figure.facecolor"] = self._colours["background"]
        plt.rcParams["axes.facecolor"] = self._colours["background"]
        plt.rcParams["axes.edgecolor"] = self._colours["grid"]
        plt.rcParams["axes.labelcolor"] = self._colours["text"]
        plt.rcParams["text.color"] = self._colours["text"]
        plt.rcParams["xtick.color"] = self._colours["text"]
        plt.rcParams["ytick.color"] = self._colours["text"]
        plt.rcParams["grid.color"] = self._colours["grid"]
        # Grid lines are drawn behind the bars, not over them.
        plt.rcParams["axes.axisbelow"] = True
        # Every bar gets an outline in its own colour, so a one-day bar
        # on a two-year axis is still a solid line, not a faint one.
        plt.rcParams["patch.force_edgecolor"] = True
        plt.rcParams["patch.edgecolor"] = self._colours["bars"]
        plt.rcParams["patch.linewidth"] = 1
        # Short date labels ("May", "2015") that do not run into each
        # other, whatever stretch of time the chart covers.
        plt.rcParams["date.converter"] = "concise"

    def most_purchased_chart(self, rows):
        """Return a sideways bar chart of the most purchased items.

        rows are AlgorithmService's "most_purchased" rows, most first;
        the first one is drawn at the top.
        """
        labels = []
        values = []
        for row in rows:
            labels.append(row["item"])
            values.append(row["baskets"])
        return self._ranking_chart(labels, values, "Baskets")

    def most_active_members_chart(self, rows):
        """Return a sideways bar chart of the most active members.

        rows are BasketAnalytics' most active members, most first; the
        first one is drawn at the top.
        """
        labels = []
        values = []
        for row in rows:
            labels.append("Member " + str(row["member_number"]))
            values.append(row["baskets"])
        return self._ranking_chart(labels, values, "Baskets")

    def basket_sizes_chart(self, per_size):
        """Return an upright bar chart of how many baskets have each size.

        per_size is BasketAnalytics' "per_size" list, smallest first.
        """
        sizes = []
        baskets = []
        for row in per_size:
            # As text, so each size gets its own label and no 2.5 appears.
            sizes.append(str(row["size"]))
            baskets.append(row["baskets"])

        figure, axes = plt.subplots(figsize=(self.WIDTH, self.HEIGHT))
        axes.bar(sizes, baskets, color=self._colours["bars"])
        axes.set_xlabel("Different items in the basket")
        axes.set_ylabel("Baskets")
        self._whole_numbers(axes.yaxis)
        axes.grid(axis="y")
        plt.tight_layout()
        return figure

    def activity_chart(self, rows, period):
        """Return a chart of baskets over time.

        rows and period are as BasketAnalytics.activity gives them. By
        month: a line through every month, and a flat line at the
        average per month. By day: one bar for each day with baskets, at
        its real date, so a day with none is left empty.
        Raises VisualisationServiceError if period is neither.
        """
        if period != BasketAnalytics.DAY and period != BasketAnalytics.MONTH:
            raise VisualisationServiceError(
                'Activity can be drawn by "' + BasketAnalytics.DAY
                + '" or by "' + BasketAnalytics.MONTH + '", not by "'
                + str(period) + '"'
            )

        figure, axes = plt.subplots(figsize=(self.WIDTH, self.HEIGHT))
        dates = []
        baskets = []

        if period == BasketAnalytics.MONTH:
            for row in rows:
                # A month is drawn at its first day.
                dates.append(datetime.strptime(row["month"] + "-01",
                                               "%Y-%m-%d"))
                baskets.append(row["baskets"])
            average = sum(baskets) / len(baskets)
            axes.plot(dates, baskets, color=self._colours["bars"],
                      label="Baskets")
            axes.plot([dates[0], dates[-1]], [average, average],
                      color=self._colours["average"],
                      label="Average per month")
            axes.legend()
        else:
            for row in rows:
                dates.append(datetime.strptime(row["date"], "%Y-%m-%d"))
                baskets.append(row["baskets"])
            # A width of 1 is one day, so busy days touch.
            axes.bar(dates, baskets, width=1, color=self._colours["bars"])

        axes.set_ylabel("Baskets")
        self._whole_numbers(axes.yaxis)
        axes.grid(axis="y")
        plt.tight_layout()
        return figure

    def _ranking_chart(self, labels, values, axis_label):
        """Return sideways bars for labels and values, first at the top.

        matplotlib draws the first bar at the bottom, so the lists are
        reversed. The chart grows with the number of bars, so one bar
        is not stretched and twenty still fit.
        """
        labels.reverse()
        values.reverse()
        height = 0.8 + self.HEIGHT_PER_BAR * len(labels)

        figure, axes = plt.subplots(figsize=(self.WIDTH, height))
        axes.barh(labels, values, color=self._colours["bars"])
        axes.set_xlabel(axis_label)
        self._whole_numbers(axes.xaxis)
        axes.grid(axis="x")
        plt.tight_layout()
        return figure

    def _whole_numbers(self, axis):
        """Make axis count in whole numbers.

        With very few baskets matplotlib would otherwise mark 0.2, 0.4
        and so on, and part of a basket makes no sense. (Beyond the
        lecture materials: matplotlib has no rcParams setting for it.)
        """
        axis.set_major_locator(MaxNLocator(integer=True))

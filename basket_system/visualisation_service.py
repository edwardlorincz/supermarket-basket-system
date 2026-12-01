"""Drawing the charts on the Statistics page.

The VisualisationService class only draws. Each method is given rows
the page already has (from BasketAnalytics or AlgorithmService) and
returns an Altair chart; the page shows it. The class holds no data and
writes no SQL.

The charts are drawn with Altair, the chart library Streamlit itself
uses, so that hovering over a bar or point shows more about it. Altair
is beyond the lecture materials, which teach matplotlib; agreed as an
exception because a matplotlib chart in a web page is a still picture
(build log entry 97).
"""

import altair as alt

from basket_system.basket_analytics import BasketAnalytics


class VisualisationServiceError(Exception):
    """Raised when a chart is asked for in a way that cannot work."""


class VisualisationService:
    """Draws the ranking, basket size, member and activity charts."""

    # The colours the charts set themselves; the rest (background, text,
    # grid) comes from the page's theme.
    COLOURS = {
        "bars": "#2F6FED",
        "average": "#9A9A9A",
        "earlier_year": "#9A9A9A",
    }

    # The name under which a clicked bar is reported to the page.
    CLICK = "click"

    # Chart heights, in pixels. A ranking chart grows with its bars.
    HEIGHT = 320
    RANKING_HEIGHT = 40
    HEIGHT_PER_BAR = 26

    # Each chart's corner menu keeps only "Save as SVG" and "Save as
    # PNG". The other entries show the chart's code, and "Open in Vega
    # Editor" would send the chart and its data to an outside website.
    MENU = {"embedOptions": {"actions": {
        "export": True, "source": False, "compiled": False, "editor": False,
    }}}

    def most_purchased_chart(self, rows):
        """Return sideways bars of the most purchased items.

        rows are AlgorithmService's "most_purchased" rows, most first;
        the first is drawn at the top. A bar can be clicked: the page
        reads the clicked "Item".
        """
        data = []
        for row in rows:
            data.append({
                "Item": row["item"],
                "Baskets": row["baskets"],
                "% of baskets": self.share_text(row["share"]),
                "Quantity bought": row["quantity"],
            })
        return self._ranking_chart(data, "Item", [
            "Item:N", "Baskets:Q", "% of baskets:N", "Quantity bought:Q",
        ])

    def most_active_members_chart(self, rows):
        """Return sideways bars of the most active members.

        rows are BasketAnalytics' most active members, most first; the
        first is drawn at the top. A bar can be clicked: the page reads
        the clicked "Member" (its number, as text).
        """
        data = []
        for row in rows:
            data.append({
                "Member": str(row["member_number"]),
                "Baskets": row["baskets"],
                "Items bought": row["items_bought"],
            })
        return self._ranking_chart(data, "Member", [
            "Member:N", "Baskets:Q", "Items bought:Q",
        ])

    def basket_sizes_chart(self, per_size):
        """Return upright bars of how many baskets have each size.

        per_size is BasketAnalytics' "per_size" list, smallest first.
        """
        data = []
        for row in per_size:
            data.append({
                "Different items": row["size"],
                "Baskets": row["baskets"],
                "% of baskets": self.share_text(row["share"]),
            })
        return self._upright_bars(data, "Different items", "Baskets",
                                  "% of baskets")

    def baskets_per_member_chart(self, rows):
        """Return upright bars of how many members have each number of
        baskets. rows are BasketAnalytics.baskets_per_member's rows."""
        data = []
        for row in rows:
            data.append({
                "Baskets per member": row["baskets"],
                "Members": row["members"],
                "% of members": self.share_text(row["share"]),
            })
        return self._upright_bars(data, "Baskets per member", "Members",
                                  "% of members")

    def activity_chart(self, rows, period):
        """Return a chart of baskets over time.

        rows and period are as BasketAnalytics.activity gives them. By
        month: a line through every month, and a grey line at the
        average per month; hovering shows how far a month is above or
        below it. By day: one bar for each day with baskets, at its real
        date, which can be zoomed and moved along.
        Raises VisualisationServiceError if period is neither.
        """
        if period == BasketAnalytics.MONTH:
            return self._months_chart(rows)
        if period == BasketAnalytics.DAY:
            return self._days_chart(rows)
        raise VisualisationServiceError(
            'Activity can be drawn by "' + BasketAnalytics.DAY + '" or by "'
            + BasketAnalytics.MONTH + '", not by "' + str(period) + '"'
        )

    def compare_years_chart(self, comparison):
        """Return one line per year across the months of the year.

        comparison is BasketAnalytics.compare_years' result. The latest
        year is blue and earlier years grey. Hovering anywhere in a
        month's column shows every year's baskets and the change.
        """
        months = []
        lines = []
        columns = []
        for row in comparison["months"]:
            months.append(row["month"])
            column = {"Month": row["month"]}
            for year in comparison["years"]:
                if year in row["baskets"]:
                    lines.append({"Month": row["month"], "Year": year,
                                  "Baskets": row["baskets"][year]})
                    # "In 2014", not "2014": a field named only with
                    # digits would be listed first in the hover box.
                    column["In " + year] = row["baskets"][year]
            column["Change"] = self.change_text(row["change"])
            columns.append(column)

        colours = []
        for year in comparison["years"]:
            colours.append(self.COLOURS["earlier_year"])
        if len(colours) > 0:
            colours[-1] = self.COLOURS["bars"]

        hover = [alt.Tooltip("Month:N")]
        for year in comparison["years"]:
            hover.append(alt.Tooltip("In " + year + ":Q", title=year))
        hover.append(alt.Tooltip("Change:N"))

        month_axis = alt.X("Month:N", sort=months, title=None,
                           axis=alt.Axis(labelAngle=0, labelExpr=(
                               "substring(datum.value, 0, 3)")))
        line = alt.Chart(alt.Data(values=lines)).mark_line(
            point=True
        ).encode(
            x=month_axis,
            y=alt.Y("Baskets:Q", scale=alt.Scale(zero=False),
                    axis=self._count_axis("Baskets")),
            color=alt.Color("Year:N", title=None,
                            scale=alt.Scale(domain=comparison["years"],
                                            range=colours),
                            legend=alt.Legend(orient="top")),
        )
        # An invisible column over each month carries the hover box, so
        # it shows wherever the mouse is in that month.
        column = alt.Chart(alt.Data(values=columns)).mark_bar(
            opacity=0
        ).encode(x=month_axis, tooltip=hover)
        return self._finish(line + column, self.HEIGHT)

    def _ranking_chart(self, data, label, hover):
        """Return sideways bars of data's "Baskets", first at the top.

        Clicking a bar reports its label to the page (see CLICK), and
        the pointer becomes a hand over the bars. The chart grows with
        the number of bars, so one bar is not stretched and twenty
        still fit.
        """
        click = alt.selection_point(name=self.CLICK, fields=[label])
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"], cursor="pointer"
        ).encode(
            x=alt.X("Baskets:Q", axis=self._count_axis("Baskets")),
            # sort=None keeps the order given, most first at the top.
            y=alt.Y(label + ":N", sort=None, title=None),
            tooltip=hover,
        ).add_params(click)
        height = self.RANKING_HEIGHT + self.HEIGHT_PER_BAR * len(data)
        return self._finish(chart, height)

    def _upright_bars(self, data, category, count, share):
        """Return upright bars of count for each category, in order."""
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"]
        ).encode(
            x=alt.X(category + ":O", axis=alt.Axis(labelAngle=0)),
            y=alt.Y(count + ":Q", axis=self._count_axis(count)),
            tooltip=[category + ":O", count + ":Q", share + ":N"],
        )
        return self._finish(chart, self.HEIGHT)

    def _months_chart(self, rows):
        """Return the line of baskets per month and the average line."""
        total = 0
        for row in rows:
            total = total + row["baskets"]
        average = round(total / len(rows), 1)

        data = []
        for row in rows:
            # A month is drawn at its first day.
            month = row["month"] + "-01"
            data.append({"Month": month, "Line": "Baskets",
                         "Baskets": row["baskets"],
                         "Against the average": self._difference_text(
                             row["baskets"] - average)})
            data.append({"Month": month, "Line": "Average per month",
                         "Baskets": average, "Against the average": ""})

        chart = alt.Chart(alt.Data(values=data)).mark_line(
            point=True
        ).encode(
            x=alt.X("yearmonth(Month):T", title=None),
            y=alt.Y("Baskets:Q", scale=alt.Scale(zero=False),
                    axis=self._count_axis("Baskets")),
            color=alt.Color("Line:N", title=None,
                            scale=alt.Scale(
                                domain=["Baskets", "Average per month"],
                                range=[self.COLOURS["bars"],
                                       self.COLOURS["average"]]),
                            legend=alt.Legend(orient="top")),
            tooltip=[alt.Tooltip("yearmonth(Month):T", title="Month"),
                     "Line:N", "Baskets:Q", "Against the average:N"],
        )
        return self._finish(chart, self.HEIGHT)

    def _days_chart(self, rows):
        """Return one bar per day with baskets; it can be zoomed along
        the dates (scroll), moved (drag) and reset (double-click)."""
        data = []
        for row in rows:
            data.append({"Date": row["date"], "Baskets": row["baskets"]})
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"]
        ).encode(
            x=alt.X("yearmonthdate(Date):T", title=None),
            y=alt.Y("Baskets:Q", axis=self._count_axis("Baskets")),
            tooltip=[alt.Tooltip("yearmonthdate(Date):T", title="Date",
                                 format="%A %-d %B %Y"),
                     "Baskets:Q"],
        ).interactive(bind_y=False)
        return self._finish(chart, self.HEIGHT)

    def _finish(self, chart, height):
        """Give a chart its height and its trimmed corner menu."""
        return chart.properties(height=height, usermeta=self.MENU)

    def _count_axis(self, title):
        """Return an axis that counts in whole numbers, such as 400, not
        4e+2 and never 0.5 of a basket."""
        return alt.Axis(title=title, tickMinStep=1, format="d")

    def share_text(self, share):
        """Return a percentage as text; one that rounds to 0 is shown as
        "under 0.1%", not "0.0%", which would read as never. The page's
        tables use it too, so charts and tables match."""
        if share == 0:
            return "under 0.1%"
        return str(share) + "%"

    def _difference_text(self, difference):
        """Return a difference from the average, such as "+42.5" or
        "-15.0"."""
        if difference > 0:
            return "+" + str(round(difference, 1))
        return str(round(difference, 1))

    def change_text(self, change):
        """Return a percentage change as text, such as "-5.8%", or ""
        when there is none. The page's tables use it too."""
        if change is None:
            return ""
        if change > 0:
            return "+" + str(change) + "%"
        return str(change) + "%"

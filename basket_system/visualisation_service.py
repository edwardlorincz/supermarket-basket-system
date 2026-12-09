"""Drawing the charts on the Overview, Statistics and Item links pages.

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

import math

import altair as alt

from basket_system.basket_analytics import BasketAnalytics
from basket_system.filter import Filter


class VisualisationServiceError(Exception):
    """Raised when a chart is asked for in a way that cannot work."""


class VisualisationService:
    """Draws the ranking, basket size, member, activity and related
    items charts."""

    # The colours the charts set themselves; the background, text and
    # grid come from the page's light theme (build note 11). Leaf green
    # is the one brand colour; amber is used only for the second thing
    # in a comparison, such as the later year.
    COLOURS = {
        "bars": "#2F6B3F",
        "second": "#D08A1E",
        "average": "#9A9384",
        "earlier_year": "#9A9384",
        "outer_ring": "#A9CBB0",
        "label": "#1F2A24",
        "soft": "#5E655F",
    }

    # How strongly the bars that are not chosen are faded, once a bar
    # has been clicked (build notes 6 to 8).
    FADED = 0.3

    # The name under which a clicked bar is reported to the page.
    CLICK = "click"

    # Chart heights, in pixels. A ranking chart grows with its bars.
    HEIGHT = 320
    RANKING_HEIGHT = 40
    HEIGHT_PER_BAR = 26
    RINGS_HEIGHT = 460

    # Item names longer than this are cut short on the rings chart; the
    # hover box shows the whole name.
    LABEL_LENGTH = 15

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

    # The Overview's charts (build log entry 251). Each is clickable
    # where it lists things: a click reports the clicked "Label", and
    # the page draws the chart again with that bar chosen and the rest
    # faded. Streamlit cannot report clicks on a chart made of layers,
    # so a bar's number is written into its name ("whole milk · 2,363")
    # rather than drawn as a second layer of text.

    def overview_ranking_chart(self, rows, count, selected=None,
                               name="Item"):
        """Return sideways bars, first at the top, each labelled with its
        number. rows are {"Label", count, ...}: the Overview's most
        purchased items ("Baskets") or items bought again ("Members").
        selected is the chosen bar's label, or None for none."""
        data = []
        for row in rows:
            entry = dict(row)
            entry["Shown"] = self._shown(row["Label"], selected)
            entry["Name"] = row["Label"] + " · " + format(row[count], ",")
            data.append(entry)
        # The hover box shows every field given: the bar's name first
        # (called name, such as "Item"), text as it is, numbers with
        # commas.
        hover = []
        for field in rows[0]:
            if field == "Label":
                hover.append(alt.Tooltip("Label:N", title=name))
            elif isinstance(rows[0][field], str):
                hover.append(alt.Tooltip(field + ":N"))
            else:
                hover.append(alt.Tooltip(field + ":Q", format=","))
        click = alt.selection_point(name=self.CLICK, fields=["Label"])
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"], cursor="pointer",
            cornerRadiusEnd=5, height=18,
        ).encode(
            y=alt.Y("Name:N", sort=None, title=None,
                    axis=alt.Axis(labelLimit=220, labelFontSize=13)),
            x=alt.X(count + ":Q", axis=None),
            opacity=alt.Opacity("Shown:Q", scale=None, legend=None),
            tooltip=hover,
        ).add_params(click)
        height = self.RANKING_HEIGHT + 30 * len(data)
        return self._finish(chart, height)

    def overview_months_chart(self, rows, selected=None):
        """Return upright bars of baskets per month, every third month
        named under its bar. rows are BasketAnalytics.activity's months.
        A click reports the month ("2014-05") as "Label"."""
        data = []
        for row in rows:
            data.append({
                "Label": row["month"],
                "Month": self._month_text(row["month"]),
                "Baskets": row["baskets"],
                "Shown": self._shown(row["month"], selected),
            })
        click = alt.selection_point(name=self.CLICK, fields=["Label"])
        months = []
        for row in rows:
            months.append(row["month"])
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"], cursor="pointer",
            cornerRadiusTopLeft=5, cornerRadiusTopRight=5,
        ).encode(
            x=alt.X("Label:O", sort=months, title=None, axis=alt.Axis(
                labelAngle=0, labelExpr=self._every_third_month(months))),
            y=alt.Y("Baskets:Q", axis=self._count_axis(None)),
            opacity=alt.Opacity("Shown:Q", scale=None, legend=None),
            tooltip=["Month:N", "Baskets:Q"],
        ).add_params(click)
        return self._finish(chart, self.HEIGHT)

    def overview_sizes_chart(self, per_size, selected=None):
        """Return upright bars of how many baskets have each size, each
        named with its size, such as "2 items"; the share is in the hover
        box and the page's side panel (build note 4).
        A click reports the size as "Label" (text, such as "2")."""
        data = []
        for row in per_size:
            label = str(row["size"])
            data.append({
                "Label": label,
                "Size": self._size_text(row["size"]),
                "Baskets": row["baskets"],
                "% of baskets": self.share_text(row["share"]),
                "Shown": self._shown(label, selected),
            })
        click = alt.selection_point(name=self.CLICK, fields=["Label"])
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"], cursor="pointer",
            cornerRadiusTopLeft=6, cornerRadiusTopRight=6,
        ).encode(
            x=alt.X("Size:N", sort=None, title=None,
                    axis=alt.Axis(labelAngle=0, labelFontSize=12,
                                  labelOverlap=False)),
            y=alt.Y("Baskets:Q", axis=self._count_axis(None)),
            opacity=alt.Opacity("Shown:Q", scale=None, legend=None),
            tooltip=["Size:N", "Baskets:Q", "% of baskets:N"],
        ).add_params(click)
        return self._finish(chart, self.HEIGHT)

    def clickable_columns_chart(self, rows, count, selected=None):
        """Return upright bars, one per row in the order given, that can
        be clicked. rows are {"Label" (reported on a click), "Name" (shown
        under the bar), count, ...}; every field shows on hover.
        selected is the chosen bar's label, or None."""
        data = []
        for row in rows:
            entry = dict(row)
            entry["Shown"] = self._shown(row["Label"], selected)
            data.append(entry)
        hover = []
        for field in rows[0]:
            if field == "Label":
                continue
            if isinstance(rows[0][field], str):
                hover.append(field + ":N")
            else:
                hover.append(field + ":Q")
        click = alt.selection_point(name=self.CLICK, fields=["Label"])
        chart = alt.Chart(alt.Data(values=data)).mark_bar(
            color=self.COLOURS["bars"], cursor="pointer",
            cornerRadiusTopLeft=5, cornerRadiusTopRight=5,
        ).encode(
            x=alt.X("Name:N", sort=None, title=None,
                    axis=alt.Axis(labelAngle=0, labelOverlap=False)),
            y=alt.Y(count + ":Q", axis=self._count_axis(None)),
            opacity=alt.Opacity("Shown:Q", scale=None, legend=None),
            tooltip=hover,
        ).add_params(click)
        return self._finish(chart, self.HEIGHT)

    def overview_years_chart(self, comparison):
        """Return one line per year across the months: the first year in
        leaf green, the last in amber, any between in grey."""
        lines = []
        for row in comparison["months"]:
            for year in comparison["years"]:
                if year in row["baskets"]:
                    lines.append({"Month": row["month"], "Year": year,
                                  "Baskets": row["baskets"][year]})
        months = []
        for name in Filter.MONTHS:
            months.append(name)
        # As the mockup (build log entry 287): no numbers up the side and
        # no key (the side panel names the years), points with a white
        # edge, the months' first three letters underneath.
        chart = alt.Chart(alt.Data(values=lines)).mark_line(
            point=alt.OverlayMarkDef(size=70, filled=True, stroke="#FFFFFF",
                                     strokeWidth=2),
            strokeWidth=2.6,
        ).encode(
            x=alt.X("Month:N", sort=months, title=None, axis=alt.Axis(
                labelAngle=0, labelExpr="substring(datum.value, 0, 3)",
                domain=False, ticks=False, labelColor="#5E655F",
                labelFontSize=11, labelPadding=10)),
            y=alt.Y("Baskets:Q", scale=alt.Scale(zero=False), axis=None),
            color=alt.Color("Year:N", title=None, scale=alt.Scale(
                domain=comparison["years"],
                range=self._year_colours(comparison["years"])),
                legend=None),
            tooltip=["Month:N", "Year:N", "Baskets:Q"],
        ).configure_view(strokeWidth=0)
        return self._finish(chart, 256)

    def overview_year_totals_chart(self, comparison):
        """Return one upright bar per year with its total baskets, in the
        same colours as overview_years_chart."""
        data = []
        for year in comparison["years"]:
            total = comparison["totals"][year]
            data.append({"Year": year, "Baskets": total,
                         "Number": format(total, ",")})
        base = alt.Chart(alt.Data(values=data)).encode(
            x=alt.X("Year:N", title=None, axis=alt.Axis(
                labelAngle=0, labelFontSize=13, labelFontWeight="bold")),
            y=alt.Y("Baskets:Q", axis=self._count_axis(None),
                    scale=alt.Scale(nice=True)),
        )
        bars = base.mark_bar(
            cornerRadiusTopLeft=8, cornerRadiusTopRight=8, size=70,
        ).encode(
            color=alt.Color("Year:N", legend=None, scale=alt.Scale(
                domain=comparison["years"],
                range=self._year_colours(comparison["years"]))),
            tooltip=["Year:N", "Baskets:Q"],
        )
        numbers = base.mark_text(
            dy=-10, fontSize=14, fontWeight="bold",
            color=self.COLOURS["label"],
        ).encode(text="Number:N")
        chart = alt.layer(bars, numbers).properties(width=420)
        return self._finish(chart, self.HEIGHT)

    def _shown(self, label, selected):
        """Return how strongly a bar is drawn: fully when nothing is
        chosen or it is the chosen one, faded otherwise."""
        if selected is None or label == selected:
            return 1
        return self.FADED

    def _year_colours(self, years):
        """Return the colour of each year: the first leaf green, the
        last amber, any between grey."""
        colours = []
        for year in years:
            colours.append(self.COLOURS["earlier_year"])
        if len(colours) > 0:
            colours[0] = self.COLOURS["bars"]
        if len(colours) > 1:
            colours[-1] = self.COLOURS["second"]
        return colours

    def _month_text(self, month):
        """Return a month written "2014-05" as "May 2014"."""
        return Filter.MONTHS[int(month[5:7]) - 1] + " " + month[:4]

    def _size_text(self, size):
        """Return a basket size as words: "1 item" or "2 items"."""
        if size == 1:
            return "1 item"
        return str(size) + " items"

    def _every_third_month(self, months):
        """Return the Vega expression that names every third month under
        its bar, such as "Jan '14", and leaves the rest blank."""
        shown = []
        for place in range(0, len(months), 3):
            month = months[place]
            shown.append("datum.value == '" + month + "' ? '"
                         + Filter.MONTHS[int(month[5:7]) - 1][:3] + " \\'"
                         + month[2:4] + "'")
        return " : ".join(shown) + " : ''"

    def related_items_chart(self, item, related):
        """Return the breadth-first search drawn as rings round item.

        related is AlgorithmService.item_links' "related" list. item sits
        in the middle and the items found at each step on a ring of
        their own, step 1 nearest (as many rings as the search's steps,
        related_steps in settings.ini), each joined to the item it was
        reached through; a thicker line means a higher lift. Each
        ring's items are placed in the order of the items they came
        through, so they sit outside them. Hovering over a dot shows
        the item. (The dots cannot report a click: Streamlit does not
        yet support clicks on a chart made of several layers.)
        """
        # One ring per step: step 1 first, then each step's items in
        # the order of the items of the step before that they came
        # through.
        rings = []
        ring = []
        for row in related:
            if row["step"] == 1:
                ring.append(row)
        while len(ring) > 0:
            rings.append(ring)
            next_ring = []
            for parent in ring:
                for row in related:
                    if (row["step"] == parent["step"] + 1
                            and row["through"] == parent["item"]):
                        next_ring.append(row)
            ring = next_ring

        places = {item: (0.0, 0.0)}
        dots = [self._dot(item, "Chosen item", "", "", 0.0, 0.0)]
        for place in range(len(rings)):
            ring = rings[place]
            radius = float(place + 1)
            for number in range(len(ring)):
                # Spread evenly round the circle, starting on the right.
                angle = 2 * math.pi * number / len(ring)
                x = round(radius * math.cos(angle), 3)
                y = round(radius * math.sin(angle), 3)
                row = ring[number]
                places[row["item"]] = (x, y)
                dots.append(self._dot(row["item"], str(row["step"]),
                                      row["through"], row["lift"], x, y))

        lines = []
        for row in related:
            start = places[row["through"]]
            end = places[row["item"]]
            lines.append({"x": start[0], "y": start[1], "x2": end[0],
                          "y2": end[1], "Lift": row["lift"]})

        # Both axes reach half a ring past the outermost ring (at least
        # two rings, so a short search is not drawn larger) and are
        # hidden: only the positions matter.
        reach = max(2, len(rings)) + 0.5
        x = alt.X("x:Q", axis=None, scale=alt.Scale(domain=[-reach, reach]))
        y = alt.Y("y:Q", axis=None, scale=alt.Scale(domain=[-reach, reach]))
        link = alt.Chart(alt.Data(values=lines)).mark_rule(
            color=self.COLOURS["bars"], opacity=0.6
        ).encode(
            x=x, y=y, x2="x2:Q", y2="y2:Q",
            strokeWidth=alt.StrokeWidth("Lift:Q", legend=None,
                                        scale=alt.Scale(range=[1, 5])),
        )
        dot = alt.Chart(alt.Data(values=dots)).mark_circle(
            opacity=1
        ).encode(
            x=x, y=y,
            size=alt.Size("Size:Q", legend=None, scale=None),
            color=alt.Color("Colour:N", legend=None, scale=None),
            tooltip=["Item:N", "Step:N", "Linked through:N", "Lift:N"],
        )
        label = alt.Chart(alt.Data(values=dots)).mark_text(
            dy=-14, fontSize=11, color=self.COLOURS["label"]
        ).encode(x=x, y=y, text="Label:N")
        # As wide as it is tall, so the rings are circles, not ovals.
        return self._finish(link + dot + label, self.RINGS_HEIGHT).properties(
            width=self.RINGS_HEIGHT
        )

    def _dot(self, item, step, through, lift, x, y):
        """Return one dot of the rings chart, with what its hover box
        shows and how it is drawn."""
        size = 120
        colour = self.COLOURS["bars"]
        if step == "Chosen item":
            size = 400
        elif step != "1":
            # Every step after the first is drawn smaller and paler.
            size = 60
            colour = self.COLOURS["outer_ring"]
        label = item
        if len(item) > self.LABEL_LENGTH:
            label = item[:self.LABEL_LENGTH - 1] + "…"
        return {"Item": item, "Step": step, "Linked through": through,
                "Lift": lift, "x": x, "y": y, "Size": size,
                "Colour": colour, "Label": label}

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
        """Give a chart its height and its trimmed corner menu, and a
        see-through background, so it takes the colour of the white box
        it sits in rather than the cream page (build note 11)."""
        return chart.properties(height=height, usermeta=self.MENU,
                                background="transparent")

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

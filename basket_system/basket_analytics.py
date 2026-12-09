"""Working out the statistics shown on the Statistics page.

The BasketAnalytics class asks StatisticsQueries for summaries of the
baskets that pass a Filter, and turns them into what the page shows.
It writes no SQL: that is the storage classes' work.
"""

from basket_system.filter import Filter


class BasketAnalyticsError(Exception):
    """Raised when a statistic is asked for in a way that cannot work."""


class BasketAnalytics:
    """Works out member, repeat purchase, activity and basket size
    statistics for the baskets that pass a Filter."""

    # The two ways basket activity can be shown.
    DAY = "day"
    MONTH = "month"

    def __init__(self, statistics_queries, input_validator):
        """Remember the StatisticsQueries to ask and the validator to
        check list lengths with."""
        self._statistics_queries = statistics_queries
        self._validator = input_validator

    def filter_totals(self, basket_filter):
        """Return how much data passes basket_filter, as a dictionary.

        "records": every item bought, a repeat in the same basket
        counted again, so for the whole dataset it matches the rows in
        the file; "basket_lines": one line per item in a basket, a
        repeat being a quantity on that line; "members": how many
        members, "items": how many different items, and "baskets": how
        many baskets. These are the totals the scenario asks for.
        """
        baskets = 0
        basket_lines = 0
        for row in self._statistics_queries.basket_sizes(basket_filter):
            baskets = baskets + row["baskets"]
            basket_lines = basket_lines + row["size"] * row["baskets"]
        items = self._statistics_queries.item_counts(basket_filter)
        records = 0
        for item in items:
            records = records + item["quantity"]
        return {
            "records": records,
            "basket_lines": basket_lines,
            "members": self._statistics_queries.count_members(basket_filter),
            "items": len(items),
            "baskets": baskets,
        }

    def most_active_members(self, basket_filter, how_many):
        """Return the how_many members with the most baskets.

        Each is a dictionary {"member_number", "baskets",
        "items_bought"}; see StatisticsQueries.member_activity.
        Raises BasketAnalyticsError if how_many is not from 1 to 20 (or
        to the number of rows there are, when there are more).
        """
        self._check_list_length(
            how_many, self._statistics_queries.count_members(basket_filter))
        return self._statistics_queries.member_activity(
            basket_filter, how_many
        )

    def repeat_purchases(self, basket_filter, how_many):
        """Return what members bought again, as a dictionary.

        "members": how many members have a basket that passes the
        filter; "members_with_repeats": how many of them bought at
        least one item in two or more baskets; "items": the how_many
        items bought again by the most members, each {"item",
        "members"}.
        Raises BasketAnalyticsError if how_many is not from 1 to 20 (or
        to the number of rows there are, when there are more).
        """
        self._check_list_length(
            how_many,
            len(self._statistics_queries.item_counts(basket_filter)))
        repeats = self._statistics_queries.repeat_purchases(
            basket_filter, how_many
        )
        return {
            "members": self._statistics_queries.count_members(basket_filter),
            "members_with_repeats": repeats["members_with_repeats"],
            "items": repeats["items"],
        }

    def buyers_per_item(self, basket_filter):
        """Return how many members bought each item, as item: members;
        see StatisticsQueries.buyers_per_item."""
        return self._statistics_queries.buyers_per_item(basket_filter)

    def baskets_with_any(self, basket_filter, item_names):
        """Return how many baskets that pass the filter hold at least
        one of item_names; see StatisticsQueries.baskets_with_any."""
        return self._statistics_queries.baskets_with_any(basket_filter,
                                                         item_names)

    def activity(self, basket_filter, period):
        """Return how many baskets there are in each day or month.

        period is BasketAnalytics.DAY or BasketAnalytics.MONTH.
        Days are {"date", "baskets"} and list only days with a basket.
        Months are {"month", "baskets"}, such as "2015-07", and list
        every month from the first to the last, with 0 for a month that
        has no basket, so a chart does not join months that are apart.
        When basket_filter is set to one month, only that month of each
        year is listed: the others are left out by the filter, not
        empty. Both are earliest first, and empty when no basket
        passes.
        Raises BasketAnalyticsError if period is neither.
        """
        if period != self.DAY and period != self.MONTH:
            raise BasketAnalyticsError(
                'Activity can be shown by "' + self.DAY + '" or by "'
                + self.MONTH + '", not by "' + str(period) + '"'
            )
        days = self._statistics_queries.baskets_per_day(basket_filter)
        if period == self.DAY:
            return days
        months = self._months(days)
        if basket_filter.month is None:
            return months
        kept = []
        for row in months:
            if int(row["month"][5:7]) == basket_filter.month:
                kept.append(row)
        return kept

    def basket_size_summary(self, basket_filter):
        """Return the basket size statistics, as a dictionary.

        A basket's size is how many different items it holds.
        "smallest" and "largest" sizes, "average" size to one decimal
        place, and "per_size": each size with how many baskets have it
        and their share of the baskets, {"size", "baskets", "share"},
        smallest first. When no basket passes, the three sizes are None
        and "per_size" is empty.
        """
        per_size = self._statistics_queries.basket_sizes(basket_filter)
        if len(per_size) == 0:
            return {"smallest": None, "largest": None, "average": None,
                    "per_size": []}

        baskets = 0
        items = 0
        for row in per_size:
            baskets = baskets + row["baskets"]
            items = items + row["size"] * row["baskets"]

        for row in per_size:
            row["share"] = self._share(row["baskets"], baskets)

        # per_size comes smallest first, so the ends are the extremes.
        return {
            "smallest": per_size[0]["size"],
            "largest": per_size[-1]["size"],
            "average": round(items / baskets, 1),
            "per_size": per_size,
        }

    def baskets_per_member(self, basket_filter):
        """Return how many members have each number of baskets.

        Each is a dictionary {"baskets", "members", "share"}, fewest
        baskets first, where share is the percentage of the members.
        Empty when no basket passes the filter.
        """
        counts = self._statistics_queries.baskets_per_member(basket_filter)
        members = 0
        for row in counts:
            members = members + row["members"]
        for row in counts:
            row["share"] = self._share(row["members"], members)
        return counts

    def compare_years(self, basket_filter):
        """Return each month's baskets side by side for every year.

        Returns a dictionary: "years", the years found, earliest first,
        as text such as "2014"; "totals", each year's baskets; and
        "months", one row for each month of the year that has a basket
        in any year, January first: {"month": "March", "baskets":
        {"2014": 608, "2015": 573}, "change": -5.8}. Only years and
        months with at least one basket are counted, so a year with no
        basket in a month is left out of that month's "baskets", and a
        year with no basket at all is not in "years". "change" is the
        percentage change from the earliest year to the latest, or None
        when either is missing.
        """
        # Built from the days that have baskets, not from the months
        # filled with 0, so empty months and years are not counted.
        by_year = {}
        totals = {}
        for row in self.activity(basket_filter, self.DAY):
            year = row["date"][:4]
            number = int(row["date"][5:7])
            if year not in by_year:
                by_year[year] = {}
                totals[year] = 0
            by_year[year][number] = (by_year[year].get(number, 0)
                                     + row["baskets"])
            totals[year] = totals[year] + row["baskets"]

        years = sorted(by_year)
        months = []
        for number in range(1, 13):
            baskets = {}
            for year in years:
                if number in by_year[year]:
                    baskets[year] = by_year[year][number]
            if len(baskets) == 0:
                continue
            change = None
            if len(years) > 1 and years[0] in baskets \
                    and years[-1] in baskets:
                change = round((baskets[years[-1]] - baskets[years[0]])
                               * 100 / baskets[years[0]], 1)
            months.append({
                "month": Filter.MONTHS[number - 1],
                "baskets": baskets,
                "change": change,
            })
        return {"years": years, "totals": totals, "months": months}

    def percent_change_text(self, first, last):
        """Return how far last is from first as words, such as "12.5%
        fewer" or "3.0% more". A change that rounds to 100% but is not
        all of it is written "over 99.9%", so one basket left is never
        shown as none. first must be above 0."""
        more_or_fewer = "more"
        if last < first:
            more_or_fewer = "fewer"
        percent = round(abs(last - first) * 100 / first, 1)
        text = str(percent) + "%"
        if last < first and last > 0 and percent >= 100:
            text = "over 99.9%"
        return text + " " + more_or_fewer

    def _share(self, part, whole):
        """Return part as a percentage of whole, to one decimal place."""
        return round(part * 100 / whole, 1)

    def _check_list_length(self, how_many, available):
        """Raise BasketAnalyticsError if how_many is not from 1 to 20, or
        to available (how many rows there are) when that is more."""
        reason = self._validator.check_list_length(how_many, available)
        if reason is not None:
            raise BasketAnalyticsError(reason)

    def _months(self, days):
        """Add days up into months, filling months with no basket as 0.

        days are {"date", "baskets"}, earliest first.
        """
        if len(days) == 0:
            return []

        # A date is written year first, such as 2015-07-21, so its
        # first seven characters are its month.
        baskets_per_month = {}
        for day in days:
            month = day["date"][:7]
            baskets_per_month[month] = (
                baskets_per_month.get(month, 0) + day["baskets"]
            )

        first_date = days[0]["date"]
        last_date = days[-1]["date"]
        year = int(first_date[:4])
        month_number = int(first_date[5:7])
        last_year = int(last_date[:4])
        last_month_number = int(last_date[5:7])

        months = []
        while (year < last_year
               or (year == last_year and month_number <= last_month_number)):
            month = str(year) + "-" + self._two_digits(month_number)
            months.append({
                "month": month,
                "baskets": baskets_per_month.get(month, 0),
            })
            month_number = month_number + 1
            if month_number > 12:
                month_number = 1
                year = year + 1
        return months

    def _two_digits(self, number):
        """Return number as two digits, such as "07" for 7."""
        if number < 10:
            return "0" + str(number)
        return str(number)

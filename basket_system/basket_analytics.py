"""Working out the statistics shown on the Statistics page.

The BasketAnalytics class asks the BasketRepository for summaries of
the baskets that pass a Filter, and turns them into what the page
shows. It writes no SQL: the repository is the only class that does.
"""


class BasketAnalyticsError(Exception):
    """Raised when a statistic is asked for in a way that cannot work."""


class BasketAnalytics:
    """Works out member, repeat purchase, activity and basket size
    statistics for the baskets that pass a Filter."""

    # The two ways basket activity can be shown.
    DAY = "day"
    MONTH = "month"

    def __init__(self, basket_repository, input_validator):
        """Remember the repository to ask and the validator to check
        list lengths with."""
        self._repository = basket_repository
        self._validator = input_validator

    def filter_totals(self, basket_filter):
        """Return how much data passes basket_filter, as a dictionary.

        "baskets": how many baskets, and "members": how many members
        those baskets belong to. Each statistic is counted from these.
        """
        baskets = 0
        for row in self._repository.basket_sizes(basket_filter):
            baskets = baskets + row["baskets"]
        return {
            "baskets": baskets,
            "members": self._repository.count_members(basket_filter),
        }

    def most_active_members(self, basket_filter, how_many):
        """Return the how_many members with the most baskets.

        Each is a dictionary {"member_number", "baskets",
        "items_bought"}; see BasketRepository.member_activity.
        Raises BasketAnalyticsError if how_many is not from 1 to 20.
        """
        self._check_list_length(how_many)
        return self._repository.member_activity(basket_filter, how_many)

    def repeat_purchases(self, basket_filter, how_many):
        """Return what members bought again, as a dictionary.

        "members": how many members have a basket that passes the
        filter; "members_with_repeats": how many of them bought at
        least one item in two or more baskets; "items": the how_many
        items bought again by the most members, each {"item",
        "members"}.
        Raises BasketAnalyticsError if how_many is not from 1 to 20.
        """
        self._check_list_length(how_many)
        repeats = self._repository.repeat_purchases(basket_filter, how_many)
        return {
            "members": self._repository.count_members(basket_filter),
            "members_with_repeats": repeats["members_with_repeats"],
            "items": repeats["items"],
        }

    def activity(self, basket_filter, period):
        """Return how many baskets there are in each day or month.

        period is BasketAnalytics.DAY or BasketAnalytics.MONTH.
        Days are {"date", "baskets"} and list only days with a basket.
        Months are {"month", "baskets"}, such as "2015-07", and list
        every month from the first to the last, with 0 for a month that
        has no basket, so a chart does not join months that are apart.
        Both are earliest first, and empty when no basket passes.
        Raises BasketAnalyticsError if period is neither.
        """
        if period != self.DAY and period != self.MONTH:
            raise BasketAnalyticsError(
                'Activity can be shown by "' + self.DAY + '" or by "'
                + self.MONTH + '", not by "' + str(period) + '"'
            )
        days = self._repository.baskets_per_day(basket_filter)
        if period == self.DAY:
            return days
        return self._months(days)

    def basket_size_summary(self, basket_filter):
        """Return the basket size statistics, as a dictionary.

        A basket's size is how many different items it holds.
        "smallest" and "largest" sizes, "average" size to one decimal
        place, and "per_size": each size with how many baskets have it,
        {"size", "baskets"}, smallest first. When no basket passes, the
        three sizes are None and "per_size" is empty.
        """
        per_size = self._repository.basket_sizes(basket_filter)
        if len(per_size) == 0:
            return {"smallest": None, "largest": None, "average": None,
                    "per_size": []}

        baskets = 0
        items = 0
        for row in per_size:
            baskets = baskets + row["baskets"]
            items = items + row["size"] * row["baskets"]

        # per_size comes smallest first, so the ends are the extremes.
        return {
            "smallest": per_size[0]["size"],
            "largest": per_size[-1]["size"],
            "average": round(items / baskets, 1),
            "per_size": per_size,
        }

    def _check_list_length(self, how_many):
        """Raise BasketAnalyticsError if how_many is not from 1 to 20."""
        reason = self._validator.check_list_length(how_many)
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

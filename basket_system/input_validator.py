"""Checking values before they are used.

The InputValidator class holds every rule for what counts as a valid
value. The data cleaner and the forms all ask it, so each rule is
written once.

Every check returns None when the value is fine, or a plain-English
reason when it is not. A check never raises an exception, because a bad
value in a file or typed by a user is expected, not a program fault.
"""

from datetime import datetime


class InputValidator:
    """Holds the rules for valid values: member number, date, item name,
    the order of a date range, a basket size range and an item frequency
    range, the length of a statistics list, and a query typed on the
    SQL queries page."""

    # A member number has four digits, as every one in the dataset has.
    MEMBER_NUMBER_MIN = 1000
    MEMBER_NUMBER_MAX = 9999

    # The longest item name in the dataset is 25 characters.
    ITEM_NAME_MAX_LENGTH = 50

    # How many of one item one basket line may hold. The most in the
    # dataset is 4; a quantity in the millions would swamp every total.
    QUANTITY_MIN = 1
    QUANTITY_MAX = 99

    # How many rows a "most" or "least" list on the Statistics page
    # may show. More than 20 bars make a chart hard to read.
    LIST_LENGTH_MIN = 1
    LIST_LENGTH_MAX = 20

    # The date shown as an example when a date is written wrongly.
    EXAMPLE_DATE = "2015-07-21"

    DIGITS = "0123456789"

    # The earliest date a basket may have. The date pickers on the pages
    # start here too, so a stored date can always be shown in them.
    EARLIEST_DATE = "2000-01-01"

    def check_member_number(self, value):
        """Check that value is a whole number from 1000 to 9999.

        value can be text (from a file or a form) or a number.
        Returns None if it is valid, or the reason it is not.
        """
        text = str(value).strip()
        if text == "":
            return "Member number must not be empty"
        # Only the digits 0 to 9 are allowed: no sign, no decimal point.
        for character in text:
            if character not in self.DIGITS:
                return (
                    "Member number must be a whole number, not '"
                    + text + "'"
                )

        number = int(text)
        if number < self.MEMBER_NUMBER_MIN or number > self.MEMBER_NUMBER_MAX:
            return (
                "Member number must be from " + str(self.MEMBER_NUMBER_MIN)
                + " to " + str(self.MEMBER_NUMBER_MAX) + ", not " + text
            )
        return None

    def check_quantity(self, quantity):
        """Check that quantity is a whole number from 1 to 99.

        quantity is a number, as the form's quantity box gives it.
        Returns None if it is valid, or the reason it is not.
        """
        if quantity != int(quantity) or quantity < self.QUANTITY_MIN \
                or quantity > self.QUANTITY_MAX:
            shown = str(quantity)
            if quantity == int(quantity):
                shown = format(int(quantity), ",")
            return ("Quantity must be a whole number from "
                    + str(self.QUANTITY_MIN) + " to "
                    + str(self.QUANTITY_MAX) + ", not " + shown)
        return None

    def check_date(self, text, date_format, today=None):
        """Check that text is a real date in date_format, not in the
        future and not before EARLIEST_DATE.

        date_format is written the way Python writes date formats, for
        example %d-%m-%Y for 21-07-2015. today is the date and time to
        count as now; it is only given by tests, and is the real one
        otherwise.
        Returns None if the date is valid, or the reason it is not.
        """
        if today is None:
            today = datetime.now()

        text = text.strip()
        if text == "":
            return "Date must not be empty"

        try:
            the_date = datetime.strptime(text, date_format)
        except ValueError:
            example = datetime.strptime(
                self.EXAMPLE_DATE, "%Y-%m-%d"
            ).strftime(date_format)
            return (
                "Date must be a real date written like " + example
                + ", not '" + text + "'"
            )

        if the_date > today:
            return "Date cannot be in the future: " + text
        if the_date < datetime.strptime(self.EARLIEST_DATE, "%Y-%m-%d"):
            return "Date cannot be before 1 January 2000: " + text
        return None

    def check_date_order(self, date_from, date_to):
        """Check that a date range does not end before it starts.

        Both dates are text written YYYY-MM-DD, or None when that end of
        the range is not set. Written year first, an earlier date is
        also the smaller text, so the two can be compared directly.
        Returns None if the order is valid, or the reason it is not.
        """
        if date_from is None or date_to is None:
            return None
        if date_from > date_to:
            return (
                "The from date (" + date_from + ") cannot be after the "
                "to date (" + date_to + ")"
            )
        return None

    def check_basket_sizes(self, smallest, largest):
        """Check a range of basket sizes.

        smallest and largest are whole numbers, or None when that end of
        the range is not set. Each must be at least 1, and the smallest
        cannot be above the largest.
        Returns None if the range is valid, or the reason it is not.
        """
        return self._check_range(smallest, largest, "A basket size",
                                 "smallest basket size", "largest")

    def check_frequency_range(self, fewest, most):
        """Check a range of item frequencies, in numbers of baskets.

        fewest and most are whole numbers, or None when that end of the
        range is not set. Each must be at least 1, and the fewest cannot
        be above the most.
        Returns None if the range is valid, or the reason it is not.
        """
        return self._check_range(fewest, most, "A number of baskets",
                                 "fewest baskets", "most baskets")

    def _check_range(self, low, high, one_value, low_name, high_name):
        """Check a range whose ends are whole numbers or None.

        Each end that is set must be at least 1, and low cannot be above
        high. The names are used in the reasons, for example one_value
        "A basket size", low_name "smallest basket size" and high_name
        "largest".
        Returns None if the range is valid, or the reason it is not.
        """
        for value in [low, high]:
            if value is not None and value < 1:
                return one_value + " must be 1 or more, not " + str(value)
        if low is None or high is None:
            return None
        if low > high:
            return (
                "The " + low_name + " (" + str(low) + ") cannot be above "
                "the " + high_name + " (" + str(high) + ")"
            )
        return None

    def check_list_length(self, length, available=0):
        """Check how many rows a statistics list is asked to show.

        length is a whole number from 1 to 20, or up to available when
        there are more rows than that to show: the Statistics page can
        list every item or member (build log entry 256). This matters
        because the database treats a limit of -1 as "no limit", so a
        wrong length would quietly give every row.
        Returns None if it is valid, or the reason it is not.
        """
        most = max(self.LIST_LENGTH_MAX, available)
        if length < self.LIST_LENGTH_MIN or length > most:
            return (
                "A list must show from " + str(self.LIST_LENGTH_MIN)
                + " to " + str(most) + " rows, not " + str(length)
            )
        return None

    def check_select_query(self, text):
        """Check that a typed query only reads data.

        The SQL queries page is read only, so the query must start with
        SELECT (in any case, after any spaces). A query that starts
        with WITH also only reads, but it is refused on purpose: WITH is
        not in the lecture materials, and one plain rule is easier to
        explain and to trust. This is the first of two
        locks: it gives the user a plain reason. The second, in
        BasketRepository.run_select, makes the database itself refuse
        any change to the baskets or the tables.
        Returns None if the query may be run, or the reason it may not.
        """
        # Comment lines (starting --) before the first word are passed
        # over, so a query with a comment above it is allowed. A query
        # that opens with a bracket is refused here with the plain
        # reason, because SQLite does not run one either.
        start = ""
        for line in text.split("\n"):
            if line.strip().startswith("--"):
                continue
            start = start + line + "\n"
        start = start.strip()
        if start == "":
            return "Type a query to run"
        # SELECT, then anything that cannot be part of a longer word,
        # so SELECT*FROM is allowed but SELECTED is not.
        after = start[6:7]
        if start[:6].upper() != "SELECT" or after.isalnum() or after == "_":
            return (
                "Only SELECT queries can be run here; this one starts "
                "with " + start.split()[0] + ". Baskets are changed on the "
                "Records page."
            )
        return None

    def check_item_name(self, name):
        """Check that name is a usable item name.

        The name should already be tidied (see DataCleaner). It must not
        be empty, must be at most 50 characters, must contain at least
        one letter, and must not contain a semicolon: the basket list
        for AI tools joins a basket's items with one (ReportExporter).
        Nor may it be "basket_code", the name of the first column of
        the basket table for AI tools, which it would overwrite, or
        start with =, +, - or @, which Excel would run as a formula when
        the name is exported, or hold a character that cannot be shown
        (a control code), which an Excel sheet refuses. No item in the
        dataset does any of these.
        Returns None if it is valid, or the reason it is not.
        """
        if name.strip() == "":
            return "Item name must not be empty"
        if len(name) > self.ITEM_NAME_MAX_LENGTH:
            return (
                "Item name must be at most " + str(self.ITEM_NAME_MAX_LENGTH)
                + " characters, not " + str(len(name))
            )

        has_letter = False
        for character in name:
            # isalpha also counts letters outside a to z, such as é or
            # the Cyrillic and Greek ones.
            if character.isalpha():
                has_letter = True
        if not has_letter:
            return (
                "Item name must contain at least one letter, not '"
                + name + "'"
            )
        if ";" in name:
            return "Item name must not contain a semicolon (;)"
        # A character that cannot be printed, such as a control code from
        # an uploaded file, cannot be written to an Excel sheet.
        for character in name:
            if not character.isprintable():
                return ("Item name must not contain characters that "
                        "cannot be shown")
        if name[0] in "=+-@":
            return ("Item name must not start with " + name[0] + ": a "
                    "spreadsheet would read it as a formula")
        if name == "basket_code":
            return ("Item name must not be basket_code, the name of a "
                    "column in the files for AI tools")
        return None

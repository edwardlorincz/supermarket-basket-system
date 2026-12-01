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
    the order of a date range and of a basket size range, and the
    length of a statistics list."""

    # A member number has four digits, as every one in the dataset has.
    MEMBER_NUMBER_MIN = 1000
    MEMBER_NUMBER_MAX = 9999

    # The longest item name in the dataset is 25 characters.
    ITEM_NAME_MAX_LENGTH = 50

    # How many rows a "most" or "least" list on the Statistics page
    # may show. More than 20 bars make a chart hard to read.
    LIST_LENGTH_MIN = 1
    LIST_LENGTH_MAX = 20

    # The date shown as an example when a date is written wrongly.
    EXAMPLE_DATE = "2015-07-21"

    DIGITS = "0123456789"
    LETTERS = "abcdefghijklmnopqrstuvwxyz"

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

    def check_date(self, text, date_format, today=None):
        """Check that text is a real date in date_format, not in the future.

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
        for size in [smallest, largest]:
            if size is not None and size < 1:
                return "A basket size must be 1 or more, not " + str(size)
        if smallest is None or largest is None:
            return None
        if smallest > largest:
            return (
                "The smallest basket size (" + str(smallest) + ") cannot "
                "be above the largest (" + str(largest) + ")"
            )
        return None

    def check_list_length(self, length):
        """Check how many rows a statistics list is asked to show.

        length is a whole number from 1 to 20. This matters because the
        database treats a limit of -1 as "no limit", so a wrong length
        would quietly give every row.
        Returns None if it is valid, or the reason it is not.
        """
        if length < self.LIST_LENGTH_MIN or length > self.LIST_LENGTH_MAX:
            return (
                "A list must show from " + str(self.LIST_LENGTH_MIN)
                + " to " + str(self.LIST_LENGTH_MAX) + " rows, not "
                + str(length)
            )
        return None

    def check_item_name(self, name):
        """Check that name is a usable item name.

        The name should already be tidied (see DataCleaner). It must not
        be empty, must be at most 50 characters and must contain at
        least one letter.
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
            if character.lower() in self.LETTERS:
                has_letter = True
        if not has_letter:
            return (
                "Item name must contain at least one letter, not '"
                + name + "'"
            )
        return None

"""Cleaning the rows of the dataset.

The DataCleaner class turns the raw rows from DataLoader into clean
records ready for the database. It tidies item names, leaves out rows
with a bad value, converts the values and merges repeated rows into a
quantity. It keeps a note of everything it changed or left out, for the
cleaning report.

Why repeated rows become a quantity. The same member, date and item on
two rows could be the same purchase entered twice, or the item bought
twice. The file cannot say which: it has no quantity column and no
time of day. The program reads it as bought twice, for three reasons.
A file with one row for each item bought has no other way to show a
second one. Throwing the repeats away would lose 759 of the 38,765
rows for good, while keeping them as a quantity loses nothing: the
quantities add back up to the rows in the file. And the choice changes
nothing else: a basket is one member on one date and holds each item
once, so the number of baskets, the basket sizes and the item links
are the same either way. Only the count of records (38,765, against
38,006 basket lines) and the Quantity columns show it.
"""

from datetime import datetime


class DataCleaner:
    """Cleans raw rows and remembers what it did.

    It asks an InputValidator whether each value is valid, so the rules
    are written in one place only.
    """

    def __init__(self, validator, date_format):
        """Remember the validator to ask and how dates are written.

        date_format is the dataset's date format, for example %d-%m-%Y.
        """
        self._validator = validator
        self._date_format = date_format
        self._rows_received = 0
        self._rejected = []
        self._name_changes = {}
        self._repeats_merged = 0
        self._records_produced = 0

    def tidy_item_name(self, name):
        """Return name with tidy spacing and in lowercase.

        Spaces at the start and end are removed, several spaces in a row
        become one, and capitals become small letters, so that
        " Whole  Milk " and "whole milk" are the same item. The zero-width
        space (U+200B) the pages put after a colon or an @, and the word
        joiner (U+2060) they put before a full stop (ScreenPart._plain),
        come with a name copied from them and are removed.
        """
        words = name.replace("\u200b", "").replace("\u2060", "").split()
        return " ".join(words).lower()

    def clean(self, rows):
        """Clean rows and return the records for the database.

        rows is the list from DataLoader.load(). Each record returned is
        a dictionary with "member_number" (a whole number), "date" (text
        written YYYY-MM-DD), "item" (the tidied name) and "quantity"
        (how many times that row appeared, at most
        InputValidator.QUANTITY_MAX; any row past that is left out).
        Records are in the order they first appeared in the file.
        """
        self._rows_received = len(rows)
        self._rejected = []
        self._name_changes = {}
        self._repeats_merged = 0

        # One record for each (member, date, item), found by its key.
        # Looking a key up in a dictionary takes the same time however
        # many records there are, so every row is handled once: O(n).
        records = {}

        for row in rows:
            item = self.tidy_item_name(row["item"])

            reasons = self._problems(row, item)
            if len(reasons) > 0:
                self._rejected.append((row["line"], reasons))
                continue

            if item != row["item"]:
                self._note_name_change(row["item"], item)

            member_number = int(row["member_number"])
            date = self._convert_date(row["date"])

            key = (member_number, date, item)
            if key in records:
                # A row past the 99th of one basket line is left out,
                # like any other bad row, with the reason.
                reason = self._validator.check_quantity(
                    records[key]["quantity"] + 1)
                if reason is not None:
                    self._rejected.append((row["line"], [
                        reason + " (the same member, date and item is "
                        "already on " + str(records[key]["quantity"])
                        + " rows)"]))
                    continue
                records[key]["quantity"] += 1
                self._repeats_merged += 1
            else:
                records[key] = {
                    "member_number": member_number,
                    "date": date,
                    "item": item,
                    "quantity": 1,
                }

        self._records_produced = len(records)
        return list(records.values())

    def _problems(self, row, item):
        """Return every reason this row is not valid, as a list.

        The list is empty when nothing is wrong.
        """
        checks = [
            self._validator.check_member_number(row["member_number"]),
            self._validator.check_date(row["date"], self._date_format),
            self._validator.check_item_name(item),
        ]
        reasons = []
        for reason in checks:
            if reason is not None:
                reasons.append(reason)
        return reasons

    def _note_name_change(self, old_name, new_name):
        """Count one more row whose name changed from old_name to new_name."""
        change = (old_name, new_name)
        if change in self._name_changes:
            self._name_changes[change] += 1
        else:
            self._name_changes[change] = 1

    def _convert_date(self, text):
        """Return the date in text, rewritten as YYYY-MM-DD."""
        the_date = datetime.strptime(text.strip(), self._date_format)
        return the_date.strftime("%Y-%m-%d")

    @property
    def rows_received(self):
        """How many rows were given to clean()."""
        return self._rows_received

    @property
    def rejected(self):
        """The rows left out, as a list of (line number, list of reasons)."""
        return self._rejected

    @property
    def name_changes(self):
        """The item names that were tidied.

        A list of (name in the file, tidied name, number of rows).
        """
        changes = []
        for (old_name, new_name), count in self._name_changes.items():
            changes.append((old_name, new_name, count))
        return changes

    @property
    def repeats_merged(self):
        """How many repeated rows were merged into another row's quantity."""
        return self._repeats_merged

    @property
    def records_produced(self):
        """How many records clean() returned."""
        return self._records_produced

"""Loading the supermarket dataset.

The DataLoader class gets the rows out of the CSV file exactly as they
are written. It does not judge whether a value is sensible; that is the
job of DataCleaner.
"""

import csv


class DataLoadError(Exception):
    """Raised when the dataset file cannot be used at all."""


class DataLoader:
    """Reads the dataset file and returns its rows.

    After load() has run, rows_read says how many rows the file had and
    skipped lists the rows that were left out, for the cleaning report.
    """

    # The three column headings the dataset must have.
    MEMBER_COLUMN = "Member_number"
    DATE_COLUMN = "Date"
    ITEM_COLUMN = "itemDescription"

    def __init__(self, file_path):
        """Remember where the dataset file is. Nothing is read yet."""
        self._file_path = file_path
        self._rows_read = 0
        self._skipped = []

    def load(self):
        """Read the dataset file and return its rows as a list.

        Each row is a dictionary with four keys: "line" (its line number
        in the file), "member_number", "date" and "item". The three
        values are kept as text, exactly as written in the file. A blank
        line is passed over but still counted, so "line" matches what a
        text editor shows; if a value in quotes runs over several
        lines, "line" is the last of them.

        A row with a value missing, or with too many values, is left out
        and noted in skipped.

        Raises DataLoadError if the file is missing, empty, unreadable,
        or does not have the three column headings.
        """
        self._rows_read = 0
        self._skipped = []
        rows = []

        try:
            # "utf-8-sig" reads ordinary text files, and also files saved
            # by Excel, which puts a hidden mark at the start of the file.
            with open(
                self._file_path, newline="", encoding="utf-8-sig"
            ) as file:
                reader = csv.DictReader(file)
                self._check_headings(reader.fieldnames)

                for row in reader:
                    # The reader keeps count of the lines it has read
                    # (line_num), blank ones included. Counting the
                    # rows here instead would fall behind after a blank
                    # line, because the reader does not hand those out.
                    # (line_num and csv.Error, below, are from the csv
                    # module's own documentation, not the lecture
                    # materials; build log entry 196.)
                    line = reader.line_num
                    self._rows_read += 1

                    # DictReader gives None for a value that is missing,
                    # and puts extra values under the key None.
                    if None in row:
                        self._skipped.append((line, "too many values"))
                        continue
                    if (row[self.MEMBER_COLUMN] is None
                            or row[self.DATE_COLUMN] is None
                            or row[self.ITEM_COLUMN] is None):
                        self._skipped.append((line, "a value is missing"))
                        continue

                    rows.append({
                        "line": line,
                        "member_number": row[self.MEMBER_COLUMN],
                        "date": row[self.DATE_COLUMN],
                        "item": row[self.ITEM_COLUMN],
                    })
        except FileNotFoundError:
            raise DataLoadError("Dataset file not found: " + self._file_path)
        except UnicodeDecodeError:
            raise DataLoadError(
                "Dataset file is not a readable text file: " + self._file_path
            )
        except OSError:
            # For example the path is a folder, or reading is not allowed.
            raise DataLoadError(
                "Dataset file could not be opened: " + self._file_path
            )
        except csv.Error:
            # The csv module's own error: the text is not laid out as a
            # CSV file, for example one value is far too long to be data.
            raise DataLoadError(
                "Dataset file is not a readable CSV file: " + self._file_path
            )

        return rows

    def _check_headings(self, headings):
        """Raise DataLoadError if the file is empty or a heading is missing."""
        if headings is None:
            raise DataLoadError("Dataset file is empty: " + self._file_path)
        for column in [self.MEMBER_COLUMN, self.DATE_COLUMN, self.ITEM_COLUMN]:
            if column not in headings:
                raise DataLoadError(
                    "Dataset file has no column called " + column
                )

    @property
    def rows_read(self):
        """How many rows the file had, not counting the headings."""
        return self._rows_read

    @property
    def skipped(self):
        """The rows left out, as a list of (line number, reason)."""
        return self._skipped

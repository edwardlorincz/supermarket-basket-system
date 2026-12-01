"""Settings for the Supermarket Basket system.

The Settings class reads the one settings file when the program starts,
checks every value, and gives the values to the classes that need them.
No other class has a file location or a list size written into it.
"""

import configparser
import os


class SettingsError(Exception):
    """Raised when the settings file is missing or holds a bad value."""


class Settings:
    """Reads and checks the settings file, then holds its values.

    The values can be read but not changed. One Settings object is made
    in main.py and handed to the classes that need it.
    """

    # Every section the file must have, and the values inside each one.
    REQUIRED = {
        "paths": ["dataset", "database", "exports", "log"],
        "analysis": ["starting_rows", "link_minimum", "strong_lift",
                     "related_steps"],
        "dataset": ["date_format"],
    }

    # A list on the page shows at most this many rows.
    MOST_ROWS = 20

    def __init__(self, file_path="settings.ini"):
        """Read the settings file at file_path and check it.

        Raises SettingsError if the file is missing, cannot be read,
        or has a missing or bad value.
        """
        if not os.path.exists(file_path):
            raise SettingsError("Settings file not found: " + file_path)

        # interpolation=None so the "%" signs in the date format are
        # read as plain text.
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read(file_path)
        except configparser.Error as error:
            raise SettingsError(
                "Settings file could not be read: " + str(error)
            )
        except UnicodeDecodeError:
            raise SettingsError(
                "Settings file is not a readable text file: " + file_path
            )

        self._check_all_present(parser)

        # File locations in the settings file are relative to the folder
        # the settings file is in, so the program works from any folder.
        folder = os.path.dirname(os.path.abspath(file_path))
        self._dataset_path = os.path.join(folder, parser["paths"]["dataset"])
        self._database_path = os.path.join(folder, parser["paths"]["database"])
        self._exports_folder = os.path.join(folder, parser["paths"]["exports"])
        self._log_path = os.path.join(folder, parser["paths"]["log"])

        self._starting_rows = self._whole_number_above_zero(
            parser, "starting_rows"
        )
        if self._starting_rows > self.MOST_ROWS:
            raise SettingsError(
                "starting_rows must be from 1 to " + str(self.MOST_ROWS)
                + ", not " + str(self._starting_rows)
            )
        self._link_minimum = self._whole_number_above_zero(
            parser, "link_minimum"
        )
        self._strong_lift = self._number_above_zero(parser, "strong_lift")
        self._related_steps = self._whole_number_above_zero(
            parser, "related_steps"
        )

        self._date_format = parser["dataset"]["date_format"]

    def _check_all_present(self, parser):
        """Raise SettingsError if a section or value is missing or empty."""
        for section, names in self.REQUIRED.items():
            if section not in parser:
                raise SettingsError(
                    "Settings file is missing the [" + section + "] section"
                )
            for name in names:
                if name not in parser[section]:
                    raise SettingsError(
                        "Settings file is missing " + name
                        + " in the [" + section + "] section"
                    )
                if parser[section][name].strip() == "":
                    raise SettingsError(name + " must not be empty")

    def _whole_number_above_zero(self, parser, name):
        """Return the [analysis] value called name as a whole number.

        Raises SettingsError if it is not a whole number above zero.
        """
        text = parser["analysis"][name]
        message = (
            name + " must be a whole number above zero, not '" + text + "'"
        )
        try:
            number = int(text)
        except ValueError:
            raise SettingsError(message)
        if number < 1:
            raise SettingsError(message)
        return number

    def _number_above_zero(self, parser, name):
        """Return the [analysis] value called name as a number, which may
        have a decimal point, such as 1.5.

        Raises SettingsError if it is not a number above zero.
        """
        text = parser["analysis"][name]
        message = name + " must be a number above zero, not '" + text + "'"
        try:
            number = float(text)
        except ValueError:
            raise SettingsError(message)
        if not number > 0:
            raise SettingsError(message)
        return number

    @property
    def dataset_path(self):
        """Where the supermarket dataset (CSV file) is."""
        return self._dataset_path

    @property
    def database_path(self):
        """Where the SQLite database file is."""
        return self._database_path

    @property
    def exports_folder(self):
        """The folder exported reports and charts are saved in."""
        return self._exports_folder

    @property
    def log_path(self):
        """Where the activity log file is."""
        return self._log_path

    @property
    def starting_rows(self):
        """How many rows every list on the page starts with (1 to 20)."""
        return self._starting_rows

    @property
    def link_minimum(self):
        """The fewest baskets two items must share for their link to be
        trusted."""
        return self._link_minimum

    @property
    def strong_lift(self):
        """The lift at or above which a link is strong, such as 1.5."""
        return self._strong_lift

    @property
    def related_steps(self):
        """How many steps the breadth-first search goes."""
        return self._related_steps

    @property
    def date_format(self):
        """How dates are written in the dataset, e.g. %d-%m-%Y."""
        return self._date_format

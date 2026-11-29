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
        "analysis": ["top_items", "recommendations", "strong_link_cutoff"],
        "dataset": ["date_format"],
    }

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

        self._top_items = self._whole_number_above_zero(parser, "top_items")
        self._recommendations = self._whole_number_above_zero(
            parser, "recommendations"
        )
        self._strong_link_cutoff = self._whole_number_above_zero(
            parser, "strong_link_cutoff"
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
    def top_items(self):
        """How many items the "most bought" lists show."""
        return self._top_items

    @property
    def recommendations(self):
        """How many items are recommended for a chosen item."""
        return self._recommendations

    @property
    def strong_link_cutoff(self):
        """Pairs bought together fewer times than this are ignored by BFS."""
        return self._strong_link_cutoff

    @property
    def date_format(self):
        """How dates are written in the dataset, e.g. %d-%m-%Y."""
        return self._date_format

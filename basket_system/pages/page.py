"""The base of the eight pages.

Page adds to ScreenPart what makes a page: a title with its icon, and draw(),
which every page must have. UserInterface calls draw() on whichever page
the user picks, the same way for all eight (polymorphism).
"""

from abc import ABC, abstractmethod

from basket_system.pages.screen_part import ScreenPart


class Page(ScreenPart, ABC):
    """One page of the system. Each subclass sets TITLE and draws
    itself in draw()."""

    # The page's name in the top bar and above the page.
    TITLE = ""

    @abstractmethod
    def draw(self):
        """Draw the page."""

    # Each page's icon, from the Material icons built into Streamlit,
    # shown in the top bar and beside the page's title.
    PAGE_ICONS = {
        "Overview": "home",
        "Export": "download",
        "Statistics": "bar_chart",
        "Item links": "hub",
        "SQL queries": "database",
        "Records": "shopping_basket",
        "Dataset": "dataset",
        "Activity log": "history",
    }

    def _page_title(self, title):
        """Return a page's title with its icon on a blue tile before it,
        written for st.title."""
        return (":blue-background[:material/" + self.PAGE_ICONS[title]
                + ":] " + title)

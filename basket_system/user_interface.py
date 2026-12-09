"""The screen the user sees: the top bar and the page chosen in it.

UserInterface is the router. It makes the eight pages once, handing each
only the objects it needs, sets up what the pages remember between
clicks, draws the top bar, and runs the page the user picks by calling
its draw(). The pages themselves are in the pages folder, one class per
page (build log entries 180 to 182).

The top bar has Overview on its own; Statistics, Item links and SQL
queries under Analyse, which only read; Records and Dataset under Manage
data, which can change baskets; and Export and Activity log under
Output.
"""

import os

import streamlit as st

from basket_system.filter import Filter
from basket_system.pages.activity_log_page import ActivityLogPage
from basket_system.pages.basket_form import BasketForm
from basket_system.pages.dataset_page import DatasetPage
from basket_system.pages.export_page import ExportPage
from basket_system.pages.filters_bar import FiltersBar
from basket_system.pages.item_links_page import ItemLinksPage
from basket_system.pages.overview_page import OverviewPage
from basket_system.pages.page import Page
from basket_system.pages.records_page import RecordsPage
from basket_system.pages.sql_page import SqlPage
from basket_system.pages.statistics_page import StatisticsPage


class UserInterface:
    """Makes the pages, draws the top bar and runs the chosen page."""

    # The top bar: each menu and the pages under it, in order. Pages
    # under "" stand on their own; Streamlit puts them first.
    PAGE_GROUPS = [
        ("", ["Overview"]),
        ("Analyse", ["Statistics", "Item links", "SQL queries"]),
        ("Manage data", ["Records", "Dataset"]),
        ("Output", ["Export", "Activity log"]),
    ]

    # Each menu's icon, also from the Material icons. Streamlit's top bar
    # has no setting for a menu's icon, so _page_style draws them.
    MENU_ICONS = {
        "Analyse": "query_stats",
        "Manage data": "edit_note",
        "Output": "output",
    }

    # The page shown when the program opens.
    FIRST_PAGE = "Overview"

    # The logo in the top bar's corner: the basket mark on a green tile,
    # "Basket Insights" and "Supermarket basket analytics" (build note
    # 14).
    LOGO = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "static", "logo.svg",
    )

    # Streamlit leaves 128 px above each page's title, and its theme
    # file has no setting for it. This brings the title up to 20 px
    # under the 60 px top bar.
    TITLE_SPACING = (
        '[data-testid="stMainBlockContainer"] '
        "{ padding-top: 5rem !important; }"
    )

    # How a menu's icon is drawn before its name: in the icon font
    # Streamlit already uses for the pages' icons, at the same size and
    # colour.
    MENU_ICON_LOOK = (
        '[data-testid="stTopNavSection"] > span::before '
        '{ font-family: "Material Symbols Rounded"; font-size: 16px; '
        "color: #5E655F; margin-right: 0.5rem; "
        "vertical-align: -0.2em; font-weight: 400; }"
    )

    # The shared look the theme file cannot set (build notes 11 to 16):
    # large page titles, white boxes with rounded corners, the Overview's
    # finding cards, section headings and cream side panels. Boxes are
    # found by the key each page gives them, which starts "bi-box-".
    LOOK = """
h1 { font-size: 56px !important; letter-spacing: -0.035em;
     line-height: 1.05 !important; font-weight: 800 !important; }
[class*="st-key-bi-box-"] { background: #FFFFFF; border-radius: 26px;
     padding: 20px 22px; }
[data-testid="stMetric"] { background: #FFFFFF; border-radius: 22px; }
.bi-cards { display: grid; grid-template-columns: repeat(3, 1fr);
     gap: 14px; }
.bi-card { display: flex; flex-direction: column; background: #FFFFFF;
     border: 1px solid #E6DFD0; border-radius: 22px; padding: 18px 20px;
     text-decoration: none !important; color: #1F2A24 !important;
     transition: border-color .2s, transform .2s; }
.bi-card:hover { border-color: #2F6B3F; transform: translateY(-2px); }
.bi-k { font-size: 12px; font-weight: 700; letter-spacing: .08em;
     text-transform: uppercase; color: #5E655F; }
.bi-big { font-size: 40px; font-weight: 800; letter-spacing: -.03em;
     margin: 6px 0 4px; line-height: 1.1; }
.bi-say { color: #5E655F; font-size: 14px; line-height: 1.4; flex: 1; }
.bi-go { margin-top: 10px; font-size: 13px; font-weight: 700;
     color: #2F6B3F; }
.bi-sec-head { scroll-margin-top: 90px; }
.bi-sec-head h2 { margin: 3px 0 0; padding: 0; font-size: 26px;
     letter-spacing: -.02em; font-weight: 800; }
.bi-side { background: #FBF6EC; border-radius: 20px; padding: 18px;
     font-size: 14px; line-height: 1.45; color: #5E655F; }
.bi-side b { color: #1F2A24; }
.bi-side-t { font-size: 17px; font-weight: 800; color: #1F2A24;
     letter-spacing: -.01em; }
.bi-n { display: block; font-size: 34px; font-weight: 800;
     color: #1F2A24; letter-spacing: -.02em; line-height: 1;
     margin: 6px 0 2px; }
.bi-side hr { border: 0; border-top: 1px solid #E6DFD0; margin: 12px 0; }
.bi-side p { margin: 0; }
.bi-row { display: flex; justify-content: space-between; gap: 10px;
     padding: 3px 0; }
.bi-row b { text-align: right; }
.bi-hint { font-size: 12.5px; }
.bi-circles { width: 100%; height: auto; display: block; }
"""

    def __init__(self, settings, data_loader, input_validator, data_cleaner,
                 basket_repository, activity_logger, basket_analytics,
                 algorithm_service, visualisation_service, report_exporter):
        """Make each page, handing it only the objects it asks.

        The two parts that are not pages, the Filters bar (Records,
        Statistics and Item links) and the basket form (Records), are
        made once and handed to the pages that use them.
        """
        log = activity_logger
        export = report_exporter
        filters = FiltersBar(log, export, input_validator, basket_repository)
        form = BasketForm(log, export, input_validator, data_cleaner,
                          basket_repository)
        self._dataset_page = DatasetPage(log, export, settings, data_loader,
                                         data_cleaner, basket_repository)
        pages = [
            OverviewPage(log, export, basket_analytics, algorithm_service,
                         visualisation_service),
            StatisticsPage(log, export, settings, basket_analytics,
                           algorithm_service, visualisation_service,
                           filters),
            ItemLinksPage(log, export, settings, algorithm_service,
                          visualisation_service, filters),
            SqlPage(log, export, input_validator, basket_repository),
            RecordsPage(log, export, basket_repository, filters, form),
            self._dataset_page,
            ExportPage(log, export),
            ActivityLogPage(log, export, settings),
        ]
        # Each page by its title, as the top bar names it.
        self._pages = {}
        for page in pages:
            self._pages[page.TITLE] = page

    @staticmethod
    def show_start_up_error(message):
        """Show why the system could not start, and nothing else."""
        st.set_page_config(page_title=Page.SYSTEM_NAME)
        st.title("The system could not start")
        st.error(Page._plain(message))

    def run(self):
        """Draw the top bar and the page the user is on."""
        st.set_page_config(page_title=Page.APP_NAME, layout="wide")
        st.html(self._page_style())

        self._start_session()
        st.logo(self.LOGO, size="large")
        current_page = st.navigation(self._make_pages(), position="top")
        current_page.run()

    def _start_session(self):
        """The first time a user opens the program, load the dataset on
        a first start (a new database: no baskets and no members; see
        DatasetPage.start_up) and set up what the pages remember
        between clicks. Later reruns change nothing here."""
        if "cleaning_report" not in st.session_state:
            # Why the activity log could not be written, if it could
            # not; set first, as loading the dataset writes to the log.
            st.session_state["log_problem"] = None
            self._dataset_page.start_up()
            # What the Filters bar (shared by Records, Statistics and
            # Item links), the basket form and the Records table
            # remember between clicks.
            st.session_state["filter"] = Filter()
            st.session_state["notice"] = None
            st.session_state["table_version"] = 0
            st.session_state["filters_version"] = 0
            st.session_state["filter_problems"] = []
            st.session_state["form_version"] = 0
            # What the Statistics page remembers: a new number each time
            # a clicked bar has been applied (see _show_clickable_chart).
            st.session_state["click_version"] = 0
            # What the Item links page remembers: a new number each time
            # a clicked row has been applied, and the item to move to.
            st.session_state["related_version"] = 0
            st.session_state["links_next_item"] = None
            # What the Overview remembers: the bar chosen on each of its
            # charts, and a new number for a chart each time one of its
            # clicks has been applied (see OverviewPage._clickable).
            st.session_state["overview_chosen"] = {}
            st.session_state["overview_versions"] = {}

    # The top bar

    def _make_pages(self):
        """Return the pages for the top bar, as a dictionary of menu
        name: its Streamlit pages, in the order of PAGE_GROUPS."""

        menus = {}
        # Each page by its title, so a page can link to another one (see
        # ScreenPart._page_link).
        st.session_state["top_bar_pages"] = {}
        for heading, titles in self.PAGE_GROUPS:
            menus[heading] = []
            for title in titles:
                menus[heading].append(st.Page(
                    self._pages[title].draw,
                    title=title,
                    icon=":material/" + Page.PAGE_ICONS[title] + ":",
                    url_path=title.lower().replace(" ", "-"),
                    default=(title == self.FIRST_PAGE),
                ))
                st.session_state["top_bar_pages"][title] = menus[heading][-1]
        return menus

    def _page_style(self):
        """Return the CSS the theme file cannot set: the space above
        each title, and an icon before each menu's name.

        CSS is beyond the lecture materials; it is part of the Streamlit
        exception. It relies on Streamlit's own names for parts of the
        page ("stTopNavSection"), which requirements.txt holds still by
        pinning the Streamlit version; if they changed, the icons would
        disappear and nothing would break.
        """
        rules = [self.TITLE_SPACING, self.MENU_ICON_LOOK, self.LOOK]
        # The bar shows the pages with no menu first, then each menu, in
        # the order of PAGE_GROUPS; a menu is found by its place in it.
        place = 0
        for heading, titles in self.PAGE_GROUPS:
            if heading == "":
                place = place + len(titles)
        for heading, titles in self.PAGE_GROUPS:
            if heading != "":
                place = place + 1
                rules.append(
                    ":nth-child(" + str(place) + ") > [aria-haspopup] > "
                    '[data-testid="stTopNavSection"] > span::before '
                    '{ content: "' + self.MENU_ICONS[heading] + '"; }'
                )
        return "<style>" + " ".join(rules) + "</style>"

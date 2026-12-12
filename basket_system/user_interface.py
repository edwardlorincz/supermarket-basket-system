"""The screen the user sees: the top bar and the page chosen in it.

UserInterface is the router. It makes the eight pages once, handing each
only the objects it needs, sets up what the pages remember between
clicks, draws the top bar, and runs the page the user picks by calling
its draw(). The pages themselves are in the pages folder, one class per
page.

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
        "Analyse": "search",
        "Manage data": "edit_note",
        "Output": "open_in_new",
    }

    # The page shown when the program opens.
    FIRST_PAGE = "Overview"

    # The logo in the top bar's corner: the basket mark on a green tile,
    # "Basket Insights" and "Supermarket basket analytics".
    LOGO = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "static", "logo.svg",
    )

    # Streamlit leaves 128 px above each page's title, and its theme
    # file has no setting for it. This brings the title up to 20 px
    # under the 60 px top bar.
    TITLE_SPACING = (
        '[data-testid="stMainBlockContainer"] '
        "{ padding-top: 6.5rem !important; }"
    )

    # How a menu's icon is drawn before its name: in the icon font
    # Streamlit already uses for the pages' icons, at the same size and
    # colour.
    MENU_ICON_LOOK = (
        '[data-testid="stTopNavSection"] > span::before '
        '{ font-family: "Material Symbols Rounded"; font-size: 15px; '
        "color: #5E655F; margin-right: 7px; "
        "vertical-align: -0.2em; font-weight: 400; }"
    )

    # The shared look the theme file cannot set:
    # large page titles, white boxes with rounded corners, the Overview's
    # finding cards, section headings and cream side panels. Boxes are
    # found by the key each page gives them, which starts "bi-box-".
    LOOK = """
h1 { font-size: 56px !important; letter-spacing: -0.035em;
     line-height: 1 !important; font-weight: 700 !important;
     padding: 0 !important; }
[class*="st-key-bi-box-"] { background: #FFFFFF; border-radius: 26px;
     padding: 20px 22px; }
[data-testid="stMetric"] { background: #FFFFFF; border-radius: 22px; }
.bi-cards { display: grid; grid-template-columns: repeat(3, 1fr);
     gap: 14px; margin-top: 18px; }
.bi-card { display: flex; flex-direction: column; background: #FFFFFF;
     border: 1px solid #E6DFD0; border-radius: 28px;
     padding: 22px 22px 18px; min-height: 207px; box-sizing: border-box;
     text-decoration: none !important; color: #1F2A24 !important;
     transition: border-color .2s, transform .2s; }
.bi-card:hover { border-color: #2F6B3F; transform: translateY(-2px); }
.bi-k { font-size: 12px; font-weight: 700; letter-spacing: .08em;
     text-transform: uppercase; color: #5E655F; }
[data-testid="stMetricValue"] div { font-weight: 800; letter-spacing: -.02em; }
/* The finding cards' sizes. */
.bi-big { font-size: 62px; font-weight: 800; letter-spacing: -.04em;
     margin: 14px 0 0; line-height: .95; color: #1F2A24; }
.bi-say { color: #1F2A24; font-size: 16px; font-weight: 600;
     line-height: 20px; margin-top: 8px; flex: 1; }
.bi-go { margin-top: 11px; font-size: 13px; font-weight: 700;
     color: #5E655F; }
.bi-card:hover .bi-go { text-decoration: underline; }
.bi-card .bi-k { line-height: 14px; letter-spacing: .08em; }
.bi-sec-head { scroll-margin-top: 90px; }
.bi-sec-head .bi-k { line-height: 14px; }
.bi-sec-head h2 { margin: 3px 0 0; padding: 0; font-size: 26px;
     letter-spacing: -.02em; font-weight: 700; line-height: 31px; }
.bi-side { background: #FBF6EC; border-radius: 20px; padding: 18px;
     font-size: 14px; line-height: 1.45; color: #5E655F; }
.bi-side b { color: #1F2A24; }
.bi-side-p { font-size: 14.5px; color: #1F2A24; margin: 6px 0 0;
     line-height: 1.45; }
.bi-side-t { font-size: 18px; font-weight: 800; color: #1F2A24;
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

/* The cream page (the theme's background is white, for the tables). */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
     background: #FBF6EC; }
/* The scrollbar takes room on the right of the page's scrolling area,
   which pushed the boxes about 5 px left of the top bar (which spans the
   whole window). The same room is kept on the left too, so the boxes and
   the bar share one middle line whatever the scrollbar's width. */
[data-testid="stMain"] { scrollbar-gutter: stable both-edges; }
/* The page: 1240 px wide at most, in the middle. */
[data-testid="stMainBlockContainer"] { max-width: 1240px;
     padding-left: 28px !important; padding-right: 28px !important;
     margin: 0 auto; }

/* The top bar: a white floating bar with rounded corners holding the
   logo on the left and the menus on the right. The current page sits
   in a soft cream pill. */
header[data-testid="stHeader"] { background: transparent !important;
     height: 80px; }
[data-testid="stToolbar"] { height: 80px; }
[data-testid="stToolbar"] > div { max-width: 1184px; height: 50px;
     margin: 12px auto 0; box-sizing: border-box; background: #FFFFFF;
     border: none; border-radius: 999px;
     box-shadow: 0 1px 0 rgba(0, 0, 0, .04), 0 6px 24px -12px
     rgba(0, 0, 0, .18);
     padding: 0 10px 0 0; display: flex; align-items: center; }
[data-testid="stToolbar"] .rc-overflow { justify-content: flex-end;
     padding: 0 !important; }
[data-testid="stTopNavLink"], [data-testid="stTopNavSection"] {
     border-radius: 999px !important; padding: 0 13px !important;
     height: 33px !important; min-height: 0 !important;
     display: flex !important; align-items: center; gap: 7px;
     font-weight: 600; color: #5E655F !important; }
/* Every menu name grey, Overview's too (Streamlit draws a link's name in
   the text colour, which made Overview look chosen on every page); only
   the page or menu you are in is dark, on a soft cream pill. */
[data-testid="stTopNavLink"] span, [data-testid="stTopNavSection"] span {
     color: #5E655F !important; margin: 0 !important; }
[data-testid="stTopNavLink"] [data-testid="stIconMaterial"] {
     font-size: 15px !important; width: 15px; }
[data-testid="stTopNavLink"][aria-current="page"] span {
     color: #1F2A24 !important; }
[data-testid="stTopNavSection"] svg { width: 12px !important;
     height: 12px !important; }
[data-testid="stTopNavSection"] > div { margin-left: 0 !important;
     width: 12px !important; }
[data-testid="stTopNavLink"]:hover, [data-testid="stTopNavSection"]:hover
     { background: transparent !important; color: #1F2A24 !important; }
[data-testid="stTopNavLink"][aria-current="page"] {
     background: #F1ECE2 !important; color: #1F2A24 !important; }

/* Controls in a section's heading sit on the right, as pills. */
[class*="st-key-bi-box-"] [data-testid="stHorizontalBlock"]:first-child
     [data-testid="stColumn"]:not(:first-child)
     [data-testid="stVerticalBlock"] { align-items: flex-end; }
/* Rows to show: the label, minus, the number and plus in one pill. */
[class*="st-key-bi-box-"] [data-testid="stNumberInput"] {
     display: flex; align-items: center; gap: 4px;
     width: fit-content !important;
     background: #FBF8F1; border-radius: 999px; padding: 3px 4px 3px 12px; }
[class*="st-key-bi-box-"] [data-testid="stNumberInput"] label {
     margin: 0; min-height: 0; }
[class*="st-key-bi-box-"] [data-testid="stNumberInput"] label p {
     font-size: 13px; font-weight: 700; color: #5E655F; white-space: nowrap; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] {
     display: flex; flex-direction: row; align-items: center; gap: 2px;
     background: transparent; border: 0; height: auto; width: auto; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] >
     div:first-child
     { width: 34px; order: 2; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputField"] {
     text-align: center; font-weight: 800; padding: 0; background: transparent;
     width: 34px; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] >
     div:last-child
     { display: contents; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepDown"],
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepUp"] {
     width: 28px; height: 28px; border-radius: 50%; background: #FFFFFF;
     border: 0; color: #1F2A24; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepDown"] { order: 1; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepUp"] { order: 3; }
/* The CSV buttons: small white pills. */
[class*="st-key-bi-box-"] [data-testid="stDownloadButton"] button {
     min-height: 0; padding: 6px 13px; border-radius: 999px;
     border: 1px solid #E6DFD0; background: #FFFFFF; }
/* The CSV buttons: "↓ CSV", 32 pixels tall, no icon. */
[class*="st-key-bi-box-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] { height: 32px !important;
     padding: 0 13px !important; gap: 0; }
[class*="st-key-bi-box-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] > span:has([data-testid="stIconMaterial"]) {
     display: none; }
[class*="st-key-bi-box-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] p::before { content: "↓ "; }
[class*="st-key-bi-box-"] [data-testid="stDownloadButton"] button p {
     font-size: 13px; font-weight: 700; color: #5E655F; }
/* The Lines / Totals switch: one pill, the chosen half in ink. */
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] {
     background: #FBF8F1; border-radius: 999px; padding: 3px; gap: 0;
     flex-wrap: nowrap; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label {
     margin: 0; padding: 5px 14px 7px; border-radius: 999px; cursor: pointer;
     display: flex; align-items: center; justify-content: center;
     gap: 0; min-height: 0; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label >
     div:last-child
     { padding: 0; margin: 0; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label p
     { margin: 0; line-height: 1.2; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label >
     div:first-child
     { display: none; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label p
     {
     font-size: 13px; font-weight: 700; color: #5E655F; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] >
     label:has(input:checked)
     { background: #1F2A24; }
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] >
     label:has(input:checked) p
     { color: #FFFFFF; }
/* The logo: big enough to read the name. */
[data-testid="stHeaderLogo"] { height: 34px !important; width: auto !important;
     max-width: none !important; }
/* A section's controls: one row of pills in the top right corner, each
   only as wide as it needs, 8 px apart. */
[class*="st-key-bi-controls-"] { gap: 8px; flex-wrap: wrap;
     justify-content: flex-end; row-gap: 8px; }
[class*="st-key-bi-controls-"] > div { width: auto !important;
     flex: 0 0 auto !important; }
/* The number in Rows to show sits on the pill's cream, not on white. */
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] *,
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] {
     background-color: transparent !important; box-shadow: none !important;
     border-color: transparent !important; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepDown"],
[class*="st-key-bi-box-"] [data-testid="stNumberInputStepUp"] {
     background-color: #FFFFFF !important; }
/* Minus and plus while pointed at, pressed or just clicked: Streamlit
   turns the icon white, which vanishes on a white button, so the icon
   stays dark on a light cream. */
[data-testid="stNumberInputStepDown"]:hover:not(:disabled),
[data-testid="stNumberInputStepUp"]:hover:not(:disabled),
[data-testid="stNumberInputStepDown"]:focus:not(:disabled),
[data-testid="stNumberInputStepUp"]:focus:not(:disabled),
[data-testid="stNumberInputStepDown"]:active:not(:disabled),
[data-testid="stNumberInputStepUp"]:active:not(:disabled) {
     background-color: #EFE9DC !important; color: #1F2A24 !important; }
/* Small text buttons in a controls row ("All 167", "Clear"): white
   pills. */
[class*="st-key-bi-controls-"] [data-testid="stBaseButton-tertiary"] {
     background: #FFFFFF; border: 1px solid #E6DFD0; border-radius: 999px;
     padding: 5px 11px; min-height: 0; }
[class*="st-key-bi-controls-"] [data-testid="stBaseButton-tertiary"] p {
     font-size: 12.5px; font-weight: 700; color: #5E655F; }
/* "Bought in [ ] to [ ] baskets": plain boxes, no minus and plus. */
.st-key-items_fewest [data-testid="stNumberInputStepDown"],
.st-key-items_fewest [data-testid="stNumberInputStepUp"],
.st-key-items_most [data-testid="stNumberInputStepDown"],
.st-key-items_most [data-testid="stNumberInputStepUp"] { display: none; }
.st-key-items_fewest [data-testid="stNumberInputContainer"] > div:first-child,
.st-key-items_most [data-testid="stNumberInputContainer"] > div:first-child,
.st-key-items_fewest [data-testid="stNumberInputField"],
.st-key-items_most [data-testid="stNumberInputField"] { width: 46px; }
.st-key-items_fewest [data-testid="stNumberInputField"],
.st-key-items_most [data-testid="stNumberInputField"] {
     background: #FFFFFF !important; border-radius: 999px;
     font-size: 13px !important; font-weight: 700 !important;
     height: 26px; line-height: 26px; }
.st-key-items_fewest [data-testid="stNumberInputField"]::placeholder,
.st-key-items_most [data-testid="stNumberInputField"]::placeholder {
     color: #5E655F; font-weight: 700; opacity: 1; }
.bi-text { color: #1F2A24; font-size: 14.5px; line-height: 1.55;
     margin: 0 0 10px; }
/* Item links: the search box on the tabs' line, at the right. */
.st-key-bi-links-search { height: 0; overflow: visible; position: relative;
     z-index: 3; }
/* The empty holder adds a gap of its own: the tabs go up by it, 14
   pixels under the line above. */
[data-testid="stLayoutWrapper"]:has(> .st-key-bi-links-search)
     + [data-testid="stTabs"] { margin-top: -18px; }
.st-key-bi-links-search > div { position: absolute; right: 0; top: -2px;
     width: 360px !important; }
/* Search boxes: white, rounded. */
.st-key-links_search [data-baseweb="select"] > div {
     background: #FFFFFF; border: 2px solid #E6DFD0; border-radius: 999px;
     min-height: 44px; padding-left: 8px; }
/* A side panel holding buttons: the cream box is a container. */
[class*="st-key-bi-sidebox-"] { background: #FBF6EC; border-radius: 20px;
     padding: 18px; }
[class*="st-key-bi-sidebox-"] .bi-side { background: none; padding: 0; }
[class*="st-key-bi-sidebox-"] [data-testid="stBaseButton-primary"],
[class*="st-key-bi-sidebox-"] [data-testid="stBaseButton-secondary"] {
     border-radius: 999px; min-height: 0; padding: 8px 10px; }
[class*="st-key-bi-sidebox-"] button p { font-size: 13px; font-weight: 700;
     white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
[class*="st-key-bi-sidebox-"] button div,
[class*="st-key-bi-sidebox-"] button [data-testid="stMarkdownContainer"] {
     min-width: 0; max-width: 100%; overflow: hidden; }
[class*="st-key-bi-sidebox-"] { align-items: stretch !important; }
[class*="st-key-bi-sidebox-"] [data-testid="stElementContainer"] {
     width: 100% !important; }
[class*="st-key-bi-sidebox-"] [data-testid="stPageLink"] a {
     justify-content: center; width: 100%; }
[class*="st-key-bi-sidebox-"] [data-testid="stPageLink"] p {
     color: #2F6B3F; font-size: 13px; font-weight: 700; }
.bi-sub { color: #5E655F; padding: 0 0 4px; }
/* A link to another page inside a section: text and arrow only, no
   page icon in front. */
[class*="st-key-bi-"] [data-testid="stPageLink"] a >
     span:first-child:not(:last-child)
     { display: none; }
/* SQL queries: the Read only pill, the query box, the tables list and
   the builder's summary. */
.bi-pill { display: inline-flex; align-items: center; background: #FFFFFF;
     border: 1px solid #E6DFD0; border-radius: 999px; padding: 7px 13px;
     font-weight: 700; font-size: 13px; color: #1F2A24; }
.st-key-sql_text textarea { font-family: ui-monospace, Menlo, Consolas,
     monospace !important; font-size: 13.5px !important; line-height: 1.6;
     background-color: #FBF8F1 !important; padding: 12px 14px 12px 58px;
     background-repeat: no-repeat; background-attachment: local;
     background-position: 0 0; }
/* The query box: cream, a light edge, 14-pixel corners. */
.st-key-sql_text [data-baseweb="textarea"] { border: 1px solid #E6DFD0;
     border-radius: 14px; background: #FBF8F1; }
.bi-sql-ctx { font-size: 14px; line-height: 17px; margin: -4px 0 0; }
/* Find a query and Build a query: small plain pills; Run query with a
   play mark before it. */
.st-key-sql_find_button button, .st-key-sql_build_button button {
     min-height: 0; height: 34px; padding: 0 14px; border-radius: 999px; }
.st-key-sql_find_button button p, .st-key-sql_build_button button p {
     font-size: 13px; font-weight: 700; }
.st-key-sql_run button { min-height: 0; height: 38px; padding: 0 18px; }
.st-key-sql_run button p { font-size: 14px; font-weight: 700; }
.st-key-sql_run button p::before { content: "▶ "; }
.bi-tl { display: block; padding: 7px 9px; border-radius: 10px;
     margin: 2px -9px; }
.bi-tl code { font-family: ui-monospace, Menlo, monospace; font-size: 12.5px;
     font-weight: 600; color: #1F2A24; background: none; padding: 0; }
.bi-tl small { display: block; font-size: 12px; color: #5E655F; }
.bi-tl.on { background: #E3F0E5; }
.bi-tl.on code { color: #1E4D2B; }
/* The builder's choices: a white box that opens a list with a line
   under each option. */
.bi-choice-l { font-size: 13px; font-weight: 600; color: #1F2A24;
     margin: 0 0 -6px; }
[class*="st-key-bi-choice-"] button { width: 100%; background: #FFFFFF;
     border: 1px solid #E6DFD0; border-radius: 12px; min-height: 40px;
     justify-content: space-between; font-weight: 500; }
[class*="st-key-bi-choice-"] button { justify-content: space-between
     !important; padding: 0 12px; }
[class*="st-key-bi-choice-"] button [data-testid="stMarkdownContainer"] {
     flex: 1; text-align: left; }
[class*="st-key-bi-choice-"] button p { font-size: 14px; }
/* The builder's Rows: a white box, minus, the number and plus. */
[class*="st-key-bi-box-"] .st-key-qb_rows [data-testid="stNumberInput"] {
     width: 100% !important; background: #FFFFFF; border: 1px solid #E6DFD0;
     border-radius: 12px; padding: 5px 6px; }
[class*="st-key-bi-box-"] .st-key-qb_rows
     [data-testid="stNumberInputContainer"] {
     width: 100%; justify-content: space-between; }
[class*="st-key-bi-box-"] .st-key-qb_rows
     [data-testid="stNumberInputStepDown"],
[class*="st-key-bi-box-"] .st-key-qb_rows [data-testid="stNumberInputStepUp"] {
     background-color: #FBF6EC !important; }
div[data-testid="stPopoverBody"] { background: #FFFFFF; padding: 6px;
     border-radius: 14px; border: 1px solid #E6DFD0; min-width: 240px; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"] [role="radiogroup"] {
     gap: 2px; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"] label {
     padding: 8px 10px; border-radius: 10px; width: 100%; margin: 0; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"] label >
     div:first-child {
     display: none; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"] label:hover {
     background: #FBF6EC; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"] label p {
     font-weight: 700; color: #1F2A24; font-size: 14px; }
div[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] p {
     font-weight: 400 !important; color: #5E655F !important;
     font-size: 12.5px !important; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"]
     label:has(input:checked) {
     background: #F4EFE3; }
div[data-testid="stPopoverBody"] [data-testid="stRadio"]
     label:has(input:checked) p {
     color: #2F6B3F; font-weight: 700; }
/* Find a query: the search pop-up. A white panel, the search
   on top over a line, the list on the left as plain rows (the chosen
   one cream), the preview on the right. */
div[role="dialog"]:has(.st-key-bi-finder) { background: #FFFFFF;
     border-radius: 22px; padding-top: 0; margin-top: 18vh !important; }
div[role="dialog"]:has(.st-key-bi-finder) > div:first-child,
div[role="dialog"]:has(.st-key-bi-finder) > button[aria-label="Close"] {
     display: none !important; }
div[role="dialog"]:has(.st-key-bi-finder) > div:nth-child(2) {
     padding: 0 !important; }
.st-key-bi-finder { gap: 0; margin: 0; }
.st-key-bi-finder [data-testid="stTextInput"] { border-bottom: 1px solid
     #E6DFD0; padding: 4px 10px 8px; }
.st-key-bi-finder [data-testid="stTextInput"] [data-baseweb="input"],
.st-key-bi-finder [data-testid="stTextInput"] [data-baseweb="base-input"] {
     border: none !important; background: #FFFFFF !important;
     box-shadow: none !important; font-size: 16px; }
.st-key-bi-finder [data-testid="stHorizontalBlock"] { gap: 0; }
.st-key-bi-finder [data-testid="stColumn"]:first-child { padding: 18px 8px
     8px; border-right: 1px solid #E6DFD0; }
.st-key-bi-finder [data-testid="stRadio"] > label p { font-size: 12px;
     font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
     color: #5E655F; padding-left: 12px; }
.st-key-bi-finder [data-testid="stRadio"] [role="radiogroup"] { gap: 4px; }
.st-key-bi-finder [data-baseweb="radio"] { padding: 9px 12px;
     border-radius: 12px; width: 100%; margin: 0; }
.st-key-bi-finder [data-baseweb="radio"] > div:first-child { display: none; }
.st-key-bi-finder [data-baseweb="radio"] p { font-weight: 700;
     font-size: 14px; color: #1F2A24; white-space: nowrap; }
.st-key-bi-finder [data-baseweb="radio"] [data-testid="stCaptionContainer"] p {
     font-weight: 400; font-size: 13px; color: #5E655F; }
.st-key-bi-finder [data-baseweb="radio"]:has(input:checked) {
     background: #F7F1E3; }
.st-key-bi-finder [data-baseweb="radio"]:hover { background: #FBF6EC; }
.st-key-bi-finder-preview { padding: 18px 20px 20px; }
.st-key-bi-finder-preview [data-testid="stHorizontalBlock"],
.st-key-bi-finder-preview .stHorizontalBlock { gap: 8px; }
.st-key-bi-finder-preview [data-testid="stButton"] button { border-radius:
     999px;
     padding: 6px 16px; }
.bi-fp-t { font-size: 17px; font-weight: 800; color: #1F2A24; }
.bi-fp-s { font-size: 13.5px; color: #5E655F; margin: 2px 0 0; }
.st-key-bi-finder-preview [data-testid="stCode"] pre { background: #FBF8F1
     !important; border: 1px solid #E6DFD0; border-radius: 12px; }
.st-key-bi-finder-preview [data-testid="stCode"] code { color: #1F2A24
     !important; font-size: 12px; }
.bi-reads { font-size: 13px; color: #5E655F; }
.bi-reads code { font-family: ui-monospace, Menlo, monospace;
     font-size: 12.5px; background: #FBF6EC; border: 1px solid #E6DFD0;
     border-radius: 999px; padding: 3px 9px; margin-left: 6px;
     color: #1F2A24; }
.bi-sum { background: #FFFFFF; border: 1px dashed #E6DFD0;
     border-radius: 12px; padding: 10px 12px; font-size: 13.5px;
     line-height: 1.45; color: #1F2A24; }
.bi-item { font-size: 48px; font-weight: 800; letter-spacing: -.04em;
     line-height: 1.05; color: #1F2A24; margin-top: 4px; }
.bi-facts { color: #5E655F; font-size: 15px; margin-top: 8px; }
.bi-facts b { color: #1F2A24; }
.bi-tree { width: 100%; height: auto; display: block; margin-top: 6px; }
/* Rows to show: the stepper and "All n" in one cream pill. */
[class*="st-key-bi-rows-"] { background: #FBF8F1; border-radius: 999px;
     padding: 3px 4px 3px 0; width: fit-content !important; flex: 0 0 auto;
     gap: 4px; }
[class*="st-key-bi-rows-"] > div { width: auto !important; flex: 0 0 auto; }
[class*="st-key-bi-rows-"] [data-testid="stNumberInput"] { background:
     transparent; padding-right: 0; }
[class*="st-key-bi-controls-"] [class*="st-key-bi-rows-"]
     [data-testid="stBaseButton-tertiary"]
     { border: 0; padding: 5px 10px; }
/* The number between minus and plus, in the middle of the pill. */
[class*="st-key-bi-box-"] [data-testid="stNumberInputField"] {
     height: 28px; line-height: 28px; padding-top: 0 !important;
     padding-bottom: 0 !important; }
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] >
     div:first-child,
[class*="st-key-bi-box-"] [data-testid="stNumberInputContainer"] >
     div:first-child > div
     { height: 28px; display: flex; align-items: center; }
/* Tables: plain, on the white section. */
.bi-tablebox { margin-top: 6px; border-top: 1px solid #E6DFD0;
     padding-top: 8px; }
.bi-halves { display: grid; grid-template-columns: 1fr 1fr; gap: 36px;
     align-items: start; }
.bi-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.bi-table th { text-align: left; color: #5E655F; font-size: 12px;
     font-weight: 700; padding: 7px 6px; border-bottom: 1px solid #E6DFD0; }
.bi-table td { padding: 7px 6px; border-bottom: 1px solid #E6DFD0;
     color: #1F2A24; font-variant-numeric: tabular-nums; }
.bi-table .n { text-align: right; }
.st-key-bi-range { background: #FBF8F1; border-radius: 999px;
     padding: 3px 6px 3px 12px; width: fit-content !important;
     flex: 0 0 auto; gap: 6px; }
.st-key-bi-range [data-testid="stNumberInput"] { background: transparent;
     padding: 0; }
.st-key-bi-range > div { width: auto !important; flex: 0 0 auto; }
.bi-range-end { font-size: 13px; font-weight: 700; color: #5E655F; }
/* The tabs: one white pill, the open tab in leaf green. */
[data-baseweb="tab-list"] { background: #FFFFFF; border-radius: 999px;
     padding: 4px; gap: 0; width: fit-content; margin-bottom: 14px; }
[data-baseweb="tab-list"] button { border-radius: 999px; padding: 0 20px;
     margin: 0; height: 37px; display: flex; align-items: center; }
[data-baseweb="tab-list"] button p { font-weight: 700; color: #5E655F;
     font-size: 14px; }
[data-baseweb="tab-list"] button[aria-selected="true"] {
     background: #2F6B3F; }
[data-baseweb="tab-list"] button[aria-selected="true"] p { color: #FFFFFF; }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {
     display: none; }
/* Records: the baskets as plain rows. Columns
   line up through a grid; only a line under each row; the items as
   chips; a hidden button over each row makes all of it clickable. */
.bi-rec { display: grid;
     grid-template-columns: 158fr 94fr 104fr 73fr 408fr;
     gap: 0; align-items: center; padding: 0; min-height: 40px;
     border-bottom: 1px solid #EFE8DA; font-size: 14px; color: #1F2A24;
     border-radius: 0; box-sizing: border-box; }
.bi-rec > span { padding: 7px 6px; }
.bi-rec .n { text-align: right; }
.bi-rec .c i { font-style: normal; display: inline-block; font-size: 12.5px;
     line-height: 15px; background: #FBF6EC; border: 1px solid #E6DFD0;
     border-radius: 999px; padding: 2px 9px; margin: 2px 3px 2px 0; }
.bi-rec-head { font-size: 12px; font-weight: 700; color: #5E655F;
     border-bottom: 1px solid #E6DFD0; min-height: 30px; }
.bi-rec.on { background: #E3F0E5; }
[class*="st-key-bi-rec-row-"] { position: relative; gap: 0; }
[class*="st-key-bi-rec-row-"]:hover .bi-rec:not(.on) { background: #FBF8F1; }
[class*="st-key-rec_open_"] { position: absolute !important; inset: 0;
     margin: 0; z-index: 1; width: 100% !important; height: 100%; }
[class*="st-key-rec_open_"] [data-testid="stButton"],
[class*="st-key-rec_open_"] button { width: 100% !important;
     height: 100% !important; opacity: 0; cursor: pointer; }
/* Previous and Next under the table. */
[class*="st-key-bi-pager-"] { margin-top: 6px; flex-wrap: nowrap; }
[class*="st-key-bi-pager-"] > div:first-child { flex: 1 1 auto !important; }
[class*="st-key-bi-pager-"] button { border-radius: 999px; min-height: 0;
     padding: 5px 14px; }
/* The chosen basket's ✕: the panel's top right corner. */
.st-key-bi-basket-panel { position: relative; }
.st-key-records_close { position: absolute; top: 12px; right: 12px;
     z-index: 2; width: auto !important; }
.st-key-records_close button { background: #FFFFFF; border-radius: 50%;
     width: 30px; height: 30px; min-height: 0; padding: 0; }
.st-key-records_close button p { display: none; }
/* The round crosses: the ✕ in the middle (its gap for the hidden text
   taken away). */
.st-key-records_close button, .st-key-form_close button {
     display: flex; align-items: center; justify-content: center; }
.st-key-records_close button span, .st-key-form_close button span {
     margin: 0 !important; }
.st-key-records_close button [data-testid="stMarkdownContainer"],
.st-key-form_close button [data-testid="stMarkdownContainer"] {
     display: none; }
/* The Add / Update form in the side panel: white
   fields on the cream, the ✕ in the top right corner. */
.st-key-bi-sidebox-form { position: relative; padding: 20px !important; }
.st-key-form_close { position: absolute; top: 14px; right: 14px; z-index: 2;
     width: auto !important; }
.st-key-form_close button { background: #FFFFFF; border-radius: 50%;
     width: 32px; height: 32px; min-height: 0; padding: 0; }
.st-key-form_close button p { display: none; }
.bi-form-t { font-size: 20px !important; margin: 2px 0 4px !important; }
.st-key-bi-sidebox-form [data-testid="stWidgetLabel"] p,
.bi-form-l { font-size: 13px; font-weight: 700; color: #1F2A24; }
.st-key-bi-sidebox-form input,
.st-key-bi-sidebox-form [data-baseweb="select"] > div,
.st-key-bi-sidebox-form [data-baseweb="input"] {
     background: #FFFFFF !important; border-radius: 12px; }
.st-key-bi-sidebox-form [data-testid="stBaseButton-tertiary"] p {
     color: #2F6B3F; font-weight: 700; }
.st-key-bi-sidebox-form [data-testid="stBaseButton-tertiary"] {
     justify-content: flex-start; padding-left: 0; }
.st-key-bi-sidebox-form [data-testid="stNumberInput"] {
     width: 100% !important; background: #FFFFFF; border: 1px solid #E6DFD0;
     border-radius: 12px; padding: 0 10px; min-height: 40px; }
.st-key-bi-sidebox-form [data-testid="stNumberInputStepDown"],
.st-key-bi-sidebox-form [data-testid="stNumberInputStepUp"] {
     display: none !important; }
.st-key-bi-sidebox-form [data-testid="stNumberInputField"] {
     text-align: left; width: 100%; font-weight: 700; }
.st-key-bi-sidebox-form [data-testid="stBaseButton-primary"],
.st-key-bi-sidebox-form [data-testid="stBaseButton-secondary"] {
     border-radius: 999px; padding: 6px 18px; }
/* Delete: a soft red box in the side panel, Confirm delete in red on one
   line. */
.st-key-bi-delete-ask { background: #FCEDE9; border-radius: 14px;
     padding: 14px; }
.st-key-bi-delete-ask p { font-size: 14px; color: #1F2A24; margin: 0; }
.st-key-records_confirm_delete button { background: #B3261E !important;
     border-color: #B3261E !important; border-radius: 999px;
     white-space: nowrap; padding: 6px 16px; }
.st-key-records_confirm_delete button p { white-space: nowrap; }
.st-key-records_cancel_delete button { border-radius: 999px;
     background: #FFFFFF; padding: 6px 16px; }
/* Dataset: the line under the title, the four
   steps with arrows, the proof line, the numbered rules, the Details
   switch and the question panel at the top. */
.bi-context { font-size: 13px; color: #5E655F; margin: 0 0 4px; }
.bi-context b { color: #1F2A24; }
.bi-context .bi-amber { color: #6B4A0C; }
.bi-steps { display: flex; align-items: stretch; gap: 8px; }
.bi-step { flex: 1; background: #FBF6EC; border-radius: 18px;
     padding: 16px; min-width: 0; }
.bi-step .bi-k { font-size: 11.5px; }
.bi-step b { display: block; font-size: 34px; font-weight: 700;
     color: #1F2A24; margin: 6px 0 4px; line-height: 1.2; }
.bi-step p { font-size: 13px; color: #5E655F; margin: 0; line-height: 1.35; }
.bi-step.kept { background: #E3F0E5; }
.bi-step.kept b { color: #1E4D2B; }
.bi-step.bad b { color: #B3261E; }
.bi-arrow { align-self: center; color: #5E655F; font-size: 15px; }
.bi-proof { font-size: 13px; color: #1F2A24; border-top: 1px solid #E6DFD0;
     padding-top: 10px; margin-top: 14px; }
.bi-rules { padding: 0; margin: 10px 0 0; list-style: none;
     counter-reset: rule; }
.bi-rules li { counter-increment: rule; position: relative;
     padding-left: 30px; margin-bottom: 12px; font-size: 13.5px;
     line-height: 1.45; color: #1F2A24; }
.bi-rules li::before { content: counter(rule); position: absolute; left: 0;
     top: 0; width: 20px; height: 20px; border-radius: 50%;
     background: #2F6B3F; color: #FFFFFF; font-size: 11px; font-weight: 800;
     display: flex; align-items: center; justify-content: center; }
.bi-tablebox code { font-family: ui-monospace, Menlo, monospace;
     font-size: 12.5px; background: #FBF6EC; border: 1px solid #E6DFD0;
     border-radius: 6px; padding: 1px 6px; color: #1F2A24; }
.st-key-bi-box-dataset-ask p { font-size: 14px; }
.st-key-dataset_reset_confirm button { background: #B3261E !important;
     border-color: #B3261E !important; }
.st-key-bi-box-dataset-ask button { border-radius: 999px; }
/* The title row's white buttons. */
.st-key-dataset_load_button button, .st-key-dataset_reset_button button {
     background: #FFFFFF; border-radius: 999px; min-height: 0; height: 40px;
     padding: 0 16px; }
.st-key-dataset_load_button button p, .st-key-dataset_reset_button button p {
     font-size: 14px; font-weight: 700; }
.st-key-dataset_load_button [data-testid="stIconMaterial"],
.st-key-dataset_reset_button [data-testid="stIconMaterial"] {
     font-size: 15px; }
/* Dataset's switch: each count in a small bubble. */
.st-key-dataset_details label p span { background: rgba(31,42,36,.08)
     !important; color: inherit !important; border-radius: 999px;
     padding: 0 7px; font-size: 12px; margin-left: 4px; }
.st-key-dataset_details label:has(input:checked) p span {
     background: rgba(255,255,255,.2) !important; }
.bi-none { display: flex; align-items: center; gap: 10px; font-size: 14px;
     color: #1F2A24; margin: 4px 0; }
.bi-none span { display: inline-flex; width: 26px; height: 26px;
     border-radius: 50%; background: #E3F0E5; color: #1E4D2B;
     align-items: center; justify-content: center; font-weight: 800; }
/* Export: the report preview as a sheet in two
   columns, the In the file list, and the two AI file cards. */
.bi-sheet { border: 1px solid #E6DFD0; border-radius: 16px;
     padding: 22px 24px 24px; }
.bi-sheet-h { display: flex; justify-content: space-between;
     align-items: flex-end; border-bottom: 2px solid #1F2A24;
     padding-bottom: 12px; margin-bottom: 6px; }
.bi-sheet-h h3 { font-size: 24px; font-weight: 700; margin: 0;
     padding: 0; letter-spacing: -.02em; }
.bi-sheet-h span { font-size: 13px; color: #5E655F; }
.bi-sheet-flow { display: grid; grid-template-columns: 1fr 1fr;
     column-gap: 34px; row-gap: 0; align-items: start;
     grid-auto-flow: row dense; }
.bi-sheet-s { min-width: 0; padding: 20px 0 6px;
     border-bottom: 1px solid #FBF8F1; }
.bi-sheet-s.wide { grid-column: 1 / -1; }
.bi-sheet-t { font-size: 15px; font-weight: 700; color: #1F2A24;
     display: flex; align-items: baseline; gap: 8px; margin-bottom: 10px; }
.bi-sheet-t i { font-style: normal; font-size: 11px; color: #9A9384;
     font-weight: 500; font-family: ui-monospace, Menlo, monospace; }
.bi-sheet-t span { margin-left: auto; font-size: 12px; font-weight: 400;
     color: #5E655F; }
.bi-sheet .bi-table { font-size: 13px; width: 100%; }
.bi-sheet .bi-table th { font-size: 11.5px; padding: 6px 8px !important;
     border-bottom: 2px solid #1F2A24; color: #5E655F;
     white-space: nowrap; }
.bi-sheet .bi-table td { padding: 6px 8px !important;
     border-bottom: 1px solid #FBF8F1; }
.bi-sheet .bi-table tr:last-child td { border-bottom: 0; }
.bi-more { font-size: 12px; color: #5E655F; margin: 0; padding: 6px 8px 0; }
.bi-note { color: #5E655F; font-size: 14px; margin: -12px 0 0; }
.bi-file-list { list-style: none; padding: 0; margin: 6px 0; }
.bi-file-list a { display: flex; gap: 6px; padding: 6px 8px; margin: 0 -8px;
     border-radius: 10px; align-items: center;
     font-size: 14px; color: #1F2A24 !important; text-decoration: none; }
.bi-file-list a:hover { background: #FFFFFF; }
.bi-file-list a:hover { color: #2F6B3F !important; }
.bi-file-list i { font-style: normal; font-size: 11px; color: #9A9384;
     width: 24px; font-family: ui-monospace, Menlo, monospace; }
.bi-file-list b { margin-left: auto; font-weight: 600; color: #5E655F; }
[class*="st-key-bi-ai-card-"] { background: #FBF6EC; border-radius: 16px;
     padding: 16px; border: 1px solid #EFE8DA; }
.bi-tag { display: inline-block; background: #E3F0E5; color: #1E4D2B;
     border-radius: 999px; padding: 2px 10px; font-size: 11.5px;
     font-weight: 700; }
.bi-ai-t { font-size: 17px; font-weight: 800; color: #1F2A24;
     margin: 10px 0 6px; }
.bi-ai-p { font-size: 13px; color: #1F2A24; margin: 0 0 10px; }
.bi-ai-pre { background: #FFFFFF; border: 1px solid #E6DFD0;
     border-radius: 10px; padding: 10px 12px; font-size: 11.5px;
     font-family: ui-monospace, Menlo, monospace; overflow-x: auto;
     white-space: pre; margin: 0; color: #1F2A24; }
[class*="st-key-bi-ai-card-"] [data-testid="stDownloadButton"] button {
     background: #FFFFFF; border-radius: 999px; min-height: 0;
     padding: 5px 13px; }
/* The AI cards keep the bigger CSV button with its icon. */
[class*="st-key-bi-ai-card-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] { height: 36px !important;
     padding: 0 14px !important; gap: 6px; }
[class*="st-key-bi-ai-card-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] > span:has([data-testid="stIconMaterial"]) {
     display: flex; }
[class*="st-key-bi-ai-card-"] [data-testid="stDownloadButton"]
     button[kind="secondary"] p::before { content: none; }
[class*="st-key-bi-export-tick-"] { gap: 6px; flex-wrap: nowrap; }
[class*="st-key-bi-export-tick-"] > div:first-child { flex: 1 1 auto
     !important; }
[class*="st-key-bi-export-tick-"] p { font-size: 13.5px; }
[class*="st-key-bi-export-group-"] { margin-top: 0; }
.st-key-bi-export-top { flex-wrap: nowrap; }
.st-key-bi-export-top > div { width: auto !important; flex: 0 0 auto
     !important; }
[class*="st-key-bi-export-group-"] .bi-k { margin: 0; }
[class*="st-key-bi-export-group-"] button p,
.st-key-bi-export-top button p { font-size: 12px !important;
     font-weight: 700; color: #2F6B3F; }
[class*="st-key-bi-export-group-"] button,
.st-key-bi-export-top button { min-height: 0; padding: 0; }
/* The Export Filters list, roomy like the log's:
   a line under the top row, each group heading and section on its own
   airy row, the row count at the right edge, level with the name. */
div[data-testid="stPopoverBody"]:has([class*="st-key-bi-export-tick-"]) {
     width: 370px; max-height: none !important; overflow: visible;
     padding: 6px 0 8px;
     border-radius: 14px; }
div[data-testid="stPopoverBody"]:has([class*="st-key-bi-export-tick-"])
     [data-testid="stVerticalBlock"] { gap: 0; }
.st-key-bi-export-top { padding: 8px 16px 10px;
     border-bottom: 1px solid #EFE8DA; margin-bottom: 2px; }
.st-key-bi-export-top p { font-size: 13px; white-space: nowrap; }
[class*="st-key-bi-export-group-"] { padding: 8px 16px 2px; }
[class*="st-key-bi-export-tick-"] { padding: 6px 16px; }
[class*="st-key-bi-export-tick-"]:hover { background: #FBF6EC; }
[class*="st-key-bi-export-tick-"] label p { font-size: 14.5px !important;
     color: #1F2A24; }
[class*="st-key-bi-export-tick-"] > div:last-child,
[class*="st-key-bi-export-tick-"] > div:last-child > div {
     width: auto !important; flex: 0 0 auto !important;
     height: auto !important; min-height: 24px; }
[class*="st-key-bi-export-tick-"] [data-testid="stCaptionContainer"] p {
     font-size: 12.5px; margin: 0; line-height: 24px; }
.st-key-bi-export-chips button { border-radius: 999px; min-height: 0;
     padding: 4px 12px; background: #FFFFFF; }
.st-key-bi-export-chips button p { font-size: 13px; }
/* Activity log: the day headings, the rows (each
   clickable through a hidden button, as on Records), the period switch
   and search, and the chosen entry's panel. */
/* Each day's name in capitals with
   its date and a line running to the right; rows 35 pixels tall. */
.bi-log-day { display: flex; align-items: center; gap: 12px;
     margin: 18px 0 6px; font-weight: 800; font-size: 12px;
     letter-spacing: .08em; text-transform: uppercase; color: #5E655F; }
.bi-log-day::after { content: ""; flex: 1; height: 1px;
     background: #E6DFD0; }
.bi-log-day small { font-weight: 600; letter-spacing: 0;
     text-transform: none; font-size: 12px; color: #9A9384; }
[data-testid="stElementContainer"]:first-child .bi-log-day {
     margin-top: -2px; }
.bi-log { display: grid; grid-template-columns: 64px 160px 1fr; gap: 10px;
     align-items: center; padding: 9px 6px; font-size: 14px;
     color: #1F2A24; border-radius: 12px; min-height: 35px;
     line-height: 17px; }
.bi-log span:first-child { color: #5E655F; font-size: 13px; }
.bi-log b { font-weight: 650; }
.bi-log .d { color: #5E655F; }
.bi-log .d { white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
     min-width: 0; }
.bi-log code { font-family: ui-monospace, Menlo, monospace;
     font-size: 12.5px; background: none; padding: 0; color: #1F2A24; }
.bi-log.failed b { color: #B3261E; }
.bi-log.on { background: #E3F0E5; }
[class*="st-key-bi-log-row-"] { position: relative; gap: 0; }
[class*="st-key-bi-log-row-"]:hover .bi-log:not(.on) { background: #FBF8F1; }
[class*="st-key-log_open_"] { position: absolute !important; inset: 0;
     margin: 0; z-index: 1; width: 100% !important; height: 100%; }
[class*="st-key-log_open_"] [data-testid="stButton"],
[class*="st-key-log_open_"] button { width: 100% !important;
     height: 100% !important; opacity: 0; cursor: pointer; }
.st-key-log_period [role="radiogroup"] { background: #FBF6EC;
     border-radius: 999px; padding: 3px; gap: 0; flex-wrap: nowrap; }
.st-key-log_period [role="radiogroup"] > label { margin: 0;
     padding: 5px 12px; border-radius: 999px; cursor: pointer; }
.st-key-log_period [role="radiogroup"] > label > div:first-child {
     display: none; }
.st-key-log_period [role="radiogroup"] > label > div:last-child {
     padding: 0; margin: 0; }
.st-key-log_period [role="radiogroup"] > label p { font-weight: 700;
     color: #5E655F; font-size: 12.5px; margin: 0; white-space: nowrap; }
.st-key-log_period [role="radiogroup"] > label:has(input:checked) {
     background: #2F6B3F !important; }
.st-key-log_period [role="radiogroup"] > label:has(input:checked) p {
     color: #FFFFFF; }
/* The log's search: one cream pill, the magnifier inside it on the
   left, wide enough for the whole hint. */
.st-key-bi-controls-log { flex-wrap: nowrap !important; }
.st-key-bi-controls-log > .st-key-log_search { width: 300px !important;
     flex: 0 0 300px !important; }
.st-key-log_search [data-testid="stTextInputRootElement"] {
     background: #FBF6EC !important; border-radius: 999px;
     border: 1px solid #FBF6EC !important; padding-left: 14px;
     height: 40px; }
.st-key-log_search [data-testid="stTextInputRootElement"]:focus-within {
     border-color: #2F6B3F !important; }
.st-key-log_search [data-testid="stTextInputRootElement"] *,
.st-key-log_search [data-baseweb="base-input"] {
     background: transparent !important; border: none !important; }
.st-key-log_search [data-testid="stTextInputIcon"] { color: #5E655F; }
.st-key-log_search input { font-size: 14px; padding-left: 8px; }
.st-key-bi-log-entry { position: relative; }
.st-key-log_close { position: absolute; top: 12px; right: 12px;
     z-index: 2; width: auto !important; }
.st-key-log_close button { background: #FFFFFF; border-radius: 50%;
     width: 30px; height: 30px; min-height: 0; padding: 0; display: flex;
     align-items: center; justify-content: center; }
.st-key-log_close button span { margin: 0 !important; }
.st-key-log_close button [data-testid="stMarkdownContainer"] {
     display: none; }
.bi-query { white-space: pre-wrap; word-break: break-word; }
.bi-detail { font-size: 13px; word-break: break-word; }
[class*="st-key-bi-log-tick-"] { flex-wrap: nowrap; }
[class*="st-key-bi-log-tick-"] > div:first-child { flex: 1 1 auto
     !important; }
.st-key-bi-log-top { flex-wrap: nowrap; }
.st-key-bi-log-top > div { width: auto !important; flex: 0 0 auto
     !important; }
.st-key-bi-log-top button p { font-size: 12px !important; font-weight: 700;
     color: #2F6B3F; }
.st-key-bi-log-top button { min-height: 0; padding: 0; }
/* The log's Filters list, roomy: 300 px wide, a line
   under "Show only", each kind on its own airy row with its count at the
   right edge. */
div[data-testid="stPopoverBody"]:has([class*="st-key-bi-log-tick-"]) {
     width: 300px; padding: 6px 0 8px; border-radius: 14px; }
div[data-testid="stPopoverBody"]:has([class*="st-key-bi-log-tick-"])
     [data-testid="stVerticalBlock"] { gap: 0; }
.st-key-bi-log-top { padding: 8px 16px 10px;
     border-bottom: 1px solid #EFE8DA; margin-bottom: 4px; }
.st-key-bi-log-top p { font-size: 13px; }
[class*="st-key-bi-log-tick-"] { padding: 9px 16px; border-radius: 0; }
[class*="st-key-bi-log-tick-"]:hover { background: #FBF6EC; }
[class*="st-key-bi-log-tick-"] label p { font-size: 14.5px !important;
     color: #1F2A24; }
[class*="st-key-bi-log-tick-"] > div:last-child { width: auto !important;
     flex: 0 0 auto !important; }
[class*="st-key-bi-log-tick-"] [data-testid="stCaptionContainer"] p {
     font-size: 12.5px; margin: 0; line-height: 24px; }
[class*="st-key-bi-log-tick-"] > div:last-child,
[class*="st-key-bi-log-tick-"] > div:last-child > div {
     height: auto !important; min-height: 24px; }
/* The title row's buttons:
   pills with bold words. Filters is white with a thin edge, a thin
   outline funnel (its own drawing: Streamlit's icon font fills
   the funnel in black) and no arrow; the green main buttons are pills. */
button[data-testid="stBaseButton-primary"],
[data-testid="stDownloadButton"] button[kind="primary"] {
     border-radius: 999px !important; padding: 0 16px !important;
     height: 40px; min-height: 40px !important; }
button[data-testid="stBaseButton-primary"] p,
[data-testid="stDownloadButton"] button[kind="primary"] p {
     font-weight: 700 !important; font-size: 14px; }
/* Their icons no bigger than the funnel's look, so neither pill seems
   bigger than the other. */
button[data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"],
[data-testid="stDownloadButton"] button[kind="primary"]
     [data-testid="stIconMaterial"] { font-size: 16px !important; }
[data-testid="stPopoverButton"]:has([data-testid="stIconMaterial"]) {
     background: #FFFFFF !important; border: 1px solid #E6DFD0 !important;
     border-radius: 999px !important; padding: 0 16px !important;
     height: 40px; min-height: 40px !important; gap: 7px !important; }
[data-testid="stPopoverButton"]:has([data-testid="stIconMaterial"]) p {
     font-weight: 700 !important; font-size: 14px; }
[data-testid="stPopoverButton"]:has([data-testid="stIconMaterial"])
     [data-testid="stIconMaterial"] { font-size: 0 !important; width: 13px;
     height: 13px; background: url("data:image/svg+xml,%3Csvg xmlns='http://ww\
w.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%231F2A24' stroke-w\
idth='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 5h16\
l-6 8v5l-4 2v-7z'/%3E%3C/svg%3E") center / 13px 13px
     no-repeat; margin-right: 0 !important; }
[data-testid="stPopoverButton"]:has([data-testid="stIconMaterial"])
     > div:last-child:not(:has(p)) { display: none; }
/* The Filters pop-up opens under its button with the two right edges
   lined up, so it stays inside the page. Streamlit centres it under the
   button, which left it hanging about 150 px past the page's right edge.
   The open button is the anchor; the pop-up is fixed to the window so
   the anchor can be used. Browsers without anchor positioning keep
   Streamlit's own placement. */
[aria-expanded="true"]:has(> [data-testid="stPopoverButton"]
     [data-testid="stIconMaterial"]) { anchor-name: --bi-open-filters; }
body:has([aria-expanded="true"] > [data-testid="stPopoverButton"]
     [data-testid="stIconMaterial"]) div[data-testid="stPopoverBody"] {
     position: fixed !important; position-anchor: --bi-open-filters;
     left: auto !important; right: anchor(right) !important;
     top: calc(anchor(bottom) + 8px) !important; margin: 0 !important;
     transform: none !important; }
/* Inside the Filters pop-up: room around the fields, and each field a
   cream box with a fine border, so it stands out from the white pop-up
   (white fields with white borders blended into it). Labels in bold, as
   on the Add basket form; the field being typed in gets a green border.
   */
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"]) {
     padding: 20px 22px 18px !important; width: 820px;
     max-width: calc(100vw - 48px);
     box-shadow: 0 12px 32px -12px rgba(0, 0, 0, .22); }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stHorizontalBlock"] { gap: 14px !important; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stWidgetLabel"] p {
     font-size: 13px; font-weight: 700; color: #1F2A24; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="input"],
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="select"] > div,
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputContainer"] {
     background: #FBF6EC !important; border: 1px solid #E6DFD0 !important;
     border-radius: 12px !important; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="input"] input,
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="base-input"],
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputContainer"] input,
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputContainer"] > div {
     background: transparent !important; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputContainer"] [data-baseweb="input"] {
     border: none !important; background: transparent !important; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="input"]:focus-within,
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-baseweb="select"] > div:focus-within,
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputContainer"]:focus-within {
     border-color: #2F6B3F !important; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputStepDown"],
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stNumberInputStepUp"] {
     background: transparent !important; color: #1F2A24; }
div[data-testid="stPopoverBody"]:has([class*="st-key-filters_"])
     [data-testid="stFormSubmitButton"] button {
     border-radius: 999px; padding: 6px 18px; }
/* The funnel's holder: only as wide as the funnel, so it sits 7 px from
   the word. */
[data-testid="stPopoverButton"]:has([data-testid="stIconMaterial"])
     > span:first-child, [data-testid="stPopoverButton"]:has(
     [data-testid="stIconMaterial"]) span:has(> [data-testid="stIconMaterial"])
     { width: 13px !important; min-width: 0 !important;
     margin: 0 !important; }
/* The title row's buttons sit 8 px apart, each icon
   6 px from its words. */
[data-testid="stHorizontalBlock"]:has(h1) button
     span:has(> [data-testid="stIconMaterial"]) {
     width: 16px !important; margin-right: 6px !important; }
[data-testid="stHorizontalBlock"]:has(h1) button
     [data-testid="stIconMaterial"] { width: 16px !important;
     margin: 0 !important; }
/* The Records panel 12 px under the switch and search. */
.st-key-bi-records-row { margin-bottom: -5px !important; }
.bi-rec-head > span { line-height: 16px; }
/* Sorting by a heading: the arrow after each one,
   the one in use in dark ink, and a button that cannot be seen over each
   heading that sorts. */
.bi-rec-head i { font-style: normal; margin-left: 4px; color: #9A9384;
     font-size: 11px; }
.bi-rec-head .on, .bi-rec-head .on i { color: #1F2A24; }
.st-key-bi-rec-headbox { position: relative; }
.st-key-bi-rec-sorts { position: absolute !important; inset: 0;
     display: grid !important; overflow: hidden;
     grid-template-columns: 158fr 94fr 104fr 73fr 408fr; z-index: 1; }
.st-key-bi-rec-sorts button p { font-size: 0; }
.st-key-bi-rec-sorts > div, .st-key-bi-rec-sorts button {
     width: 100% !important; height: 100% !important; min-height: 0; }
.st-key-bi-rec-sorts button { opacity: 0; cursor: pointer; }
.bi-context { line-height: 17px; }
[data-testid="stHorizontalBlock"]:has(h1) [data-testid="stHorizontalBlock"] {
     gap: 8px !important; }
/* Two pill sizes. On the
   page itself (the tabs, the Baskets / Basket lines switch and the two
   searches) a pill is 45 px tall with 4 px inside, so the green pill in
   it is 37 px. Inside a panel (Rows to show, the basket range, CSV, the
   log's period switch and search, Lines / Totals and the Dataset details
   switch) a pill is 34 px tall with 3 px inside, so the green pill or
   round button in it is 28 px. Each touches neither edge more than the
   other. */
[data-baseweb="tab-list"],
.st-key-records_view [role="radiogroup"] {
     height: 45px !important; padding: 4px !important;
     box-sizing: border-box; align-items: stretch !important; }
[data-baseweb="tab-list"] button,
.st-key-records_view [role="radiogroup"] > label {
     height: 37px !important; min-height: 0 !important; display: flex;
     align-items: center; padding: 0 20px !important;
     box-sizing: border-box; }
/* 14 pixels from the tabs to the box under them (the
   tabs' own gap of 16 pixels is taken back). */
[data-baseweb="tab-list"] { margin-bottom: -2px; }
.st-key-log_period [role="radiogroup"],
.st-key-dataset_details [role="radiogroup"],
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] {
     height: 34px !important; padding: 3px !important;
     box-sizing: border-box; align-items: stretch !important; }
.st-key-log_period [role="radiogroup"] > label,
.st-key-dataset_details [role="radiogroup"] > label,
[class*="st-key-bi-box-"] [data-testid="stRadio"] [role="radiogroup"] > label {
     height: 28px !important; min-height: 0 !important; display: flex;
     align-items: center; padding-top: 0 !important;
     padding-bottom: 0 !important; box-sizing: border-box; }
[class*="st-key-bi-rows-"] [data-testid="stNumberInput"],
.st-key-bi-range {
     height: 34px !important; box-sizing: border-box;
     padding-top: 3px !important; padding-bottom: 3px !important;
     align-items: center; }
[class*="st-key-bi-rows-"] [data-testid="stNumberInputStepDown"],
[class*="st-key-bi-rows-"] [data-testid="stNumberInputStepUp"] {
     width: 28px !important; height: 28px !important; }
[class*="st-key-bi-rows-"] [data-testid="stBaseButton-tertiary"] {
     height: 28px !important; min-height: 0 !important; }
[class*="st-key-bi-controls-"] [data-testid="stDownloadButton"] button {
     height: 34px !important; min-height: 0 !important;
     padding: 0 13px !important; }
[class*="st-key-bi-controls-"] [data-testid="stDownloadButton"] button p {
     font-size: 13px !important; font-weight: 700 !important; }
.st-key-log_search [data-testid="stTextInputRootElement"] {
     height: 34px !important; }
.st-key-records_search [data-baseweb="select"] > div,
.st-key-links_search [data-baseweb="select"] > div {
     height: 46px !important; min-height: 46px !important;
     box-sizing: border-box; border: 2px solid #E6DFD0 !important;
     border-radius: 999px !important; }
/* The Item links and Records searches:
   the magnifier inside on the left, the hint in a darker grey and
   semibold, and no arrow on the right (the list still opens on a click). */
.st-key-links_search [data-baseweb="select"] > div,
.st-key-records_search [data-baseweb="select"] > div {
     padding-left: 40px !important; cursor: text;
     background: #FFFFFF url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.o\
rg/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%235E655F' stroke-width='\
2.6' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cpath d='M2\
0 20l-4-4'/%3E%3C/svg%3E") 15px center / 15px 15px
     no-repeat !important; }
.st-key-links_search [data-baseweb="select"] > div > div:last-child,
.st-key-records_search [data-baseweb="select"] > div > div:last-child {
     display: none !important; }
.st-key-links_search [data-baseweb="select"] > div > div:first-child,
.st-key-records_search [data-baseweb="select"] > div > div:first-child {
     padding-left: 0 !important; }
.st-key-links_search [data-baseweb="select"] > div > div:first-child > div,
.st-key-records_search [data-baseweb="select"] > div > div:first-child > div {
     color: #5E655F !important; font-weight: 600; font-size: 14.5px; }
.st-key-links_search [data-baseweb="select"] input,
.st-key-records_search [data-baseweb="select"] input {
     color: #1F2A24 !important; font-weight: 600; }
/* Charts: ranking bars with
   the name on the left and the count after the bar; columns on faint
   lines with a name under each and, for sizes, the value above. A button
   that cannot be seen covers each bar, so a click anywhere on it chooses
   it; the others then fade. */
.bi-hb { display: grid; grid-template-columns: 157px 1fr; height: 27.5px;
     align-items: center; font-size: 14px; color: #1F2A24; cursor: pointer; }
.bi-hb .l { white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
     padding-right: 8px; }
.bi-hb .t { display: flex; align-items: center; min-width: 0; }
.bi-hb .t i { display: block; height: 18px; border-radius: 6px;
     background: #2F6B3F; transition: opacity .15s; }
.bi-hb .t b { font-size: 13px; font-weight: 700; margin-left: 7px;
     white-space: nowrap; }
/* A note after the count (the return rate on What members buy again):
   grey and lighter, so the count still reads first. */
.bi-hb .t em { font-size: 13px; font-style: normal; font-weight: 500;
     color: #5E655F; margin-left: 6px; white-space: nowrap; }
.bi-hb.off .t i { opacity: .3; }
.bi-hb:hover .t i { opacity: .85; }
.bi-cb { display: flex; flex-direction: column; cursor: pointer; }
.bi-cb .a { display: flex; flex-direction: column; justify-content: flex-end;
     align-items: center; box-sizing: border-box;
     background: linear-gradient(#EFE9DC, #EFE9DC) top / 100% 1px no-repeat,
       linear-gradient(#EFE9DC, #EFE9DC) center / 100% 1px no-repeat,
       linear-gradient(#EFE9DC, #EFE9DC) bottom / 100% 1px no-repeat; }
.bi-cb .a i { display: block; width: 72%; border-radius: 7.5px;
     background: #2F6B3F; transition: opacity .15s; }
.bi-cb .a b { font-size: 13px; font-weight: 700; color: #1F2A24;
     white-space: nowrap; margin-bottom: 6px; }
.bi-cb span { font-size: 12px; color: #5E655F; text-align: center;
     line-height: 24px; height: 24px; white-space: nowrap; }
.bi-cb.off .a i { opacity: .3; }
.bi-cb:hover .a i { opacity: .85; }
.st-key-bi-cols-size .bi-cb .a i { border-radius: 9px; }
[class*="st-key-bi-rank-row-"], [class*="st-key-bi-col-"] {
     position: relative; gap: 0; }
[class*="st-key-bi-cols-"] { flex-wrap: nowrap !important; }
[class*="st-key-bi-col-"] { flex: 1 1 0 !important; min-width: 0;
     width: auto !important; }
[class*="st-key-bi-rank-row-"] > div:has(button),
[class*="st-key-bi-col-"] > div:has(button) {
     position: absolute !important; inset: 0; margin: 0; z-index: 1;
     width: 100% !important; height: 100%; }
[class*="st-key-bi-rank-row-"] > div:has(button) button,
[class*="st-key-bi-col-"] > div:has(button) button {
     width: 100% !important; height: 100% !important; opacity: 0;
     cursor: pointer; }
/* Open in Item links: a white pill. */
.st-key-bi-pill-link a { background: #FFFFFF; border: 1px solid #E6DFD0;
     border-radius: 999px; padding: 7px 14px !important;
     text-decoration: none !important; }
.st-key-bi-pill-link a p, .st-key-bi-pill-link a span {
     font-size: 13px !important; font-weight: 700 !important;
     color: #1F2A24 !important; }
/* The Overview's side panels: a plain grey heading. */
.bi-side-h { font-size: 14px; color: #5E655F; }
.bi-context.bi-right { text-align: right; margin: -10px 0 -2px; }
/* Table rows 32 pixels tall: its line spacing. */
.bi-table td, .bi-table th { line-height: 1.25 !important; }
/* Item links. */
.bi-links-ctx { font-size: 14px; line-height: 17px; margin: -4px 0 0; }
.bi-side p.bi-intro { margin: 6px 0 0; }
.bi-side p.bi-small { margin-top: 4px; }
.bi-cap { color: #5E655F; font-size: 12.5px; line-height: 1.45;
     margin: 10px 0 0; }
.bi-lift { display: inline-block; min-width: 44px; text-align: center;
     border-radius: 999px; padding: 2px 8px; font-weight: 700;
     font-size: 13px; line-height: 1.25; }
.bi-lift.hi { background: #E3F0E5; color: #1E4D2B; }
.bi-lift.lo { background: #FBF8F1; color: #5E655F; }
.bi-plus { color: #5E655F; }
/* Tables whose rows move to an item: a grid per row, a button that
   cannot be seen over each. */
.bi-gr { display: grid; font-size: 14px; line-height: 1.25;
     border-bottom: 1px solid #E6DFD0; }
.bi-gr > span { padding: 7px 6px; }
.bi-gr .n { text-align: right; font-variant-numeric: tabular-nums; }
.bi-gr-head { font-size: 12px; font-weight: 700; color: #5E655F; }
[class*="st-key-bi-gr-row-"] { position: relative; gap: 0; }
[class*="st-key-bi-gr-row-"]:hover .bi-gr { background: #FBF6EC; }
[class*="st-key-bi-gr-row-"]:hover .bi-gr > span:first-child::after {
     content: " →"; color: #5E655F; }
[class*="st-key-links_also_go_"], [class*="st-key-links_related_go_"] {
     position: absolute !important; inset: 0; margin: 0; z-index: 1;
     width: 100% !important; height: 100%; }
[class*="st-key-links_also_go_"] [data-testid="stButton"],
[class*="st-key-links_also_go_"] button,
[class*="st-key-links_related_go_"] [data-testid="stButton"],
[class*="st-key-links_related_go_"] button { width: 100% !important;
     height: 100% !important; opacity: 0; cursor: pointer; }
/* The rings: a button that cannot be seen over each item's dot. */
.st-key-bi-rings { position: relative; gap: 0; }
.bi-rings-img { width: 100%; height: auto; display: block; }
[class*="st-key-links_ring_"] { position: absolute !important;
     width: 22px !important; height: 22px; margin: -11px 0 0 -11px;
     z-index: 1; }
[class*="st-key-links_ring_"] button { width: 22px !important;
     height: 22px !important; min-height: 0; padding: 0; opacity: 0;
     border-radius: 50%; cursor: pointer; }
/* All items: a white pill. */
.st-key-links_back { margin-top: -6px; }
.st-key-links_back button { background: #FFFFFF; border: 1px solid #E6DFD0;
     border-radius: 999px; padding: 0 14px; min-height: 0; height: 33px;
     font-size: 13.5px; font-weight: 700; color: #1F2A24; gap: 4px; }
.st-key-links_back button [data-testid="stIconMaterial"] {
     font-size: 15px; }
.st-key-links_back button:hover { border-color: #2F6B3F; color: #1F2A24; }
.st-key-links_back button p { font-size: 13.5px; font-weight: 700; }
/* How the item graph works: a white fold. */
.st-key-bi-links-how [data-testid="stExpander"] details {
     background: #FFFFFF; border: 0; border-radius: 22px; }
.st-key-bi-links-how [data-testid="stExpander"] summary {
     padding: 16px 22px; }
.st-key-bi-links-how [data-testid="stExpander"] summary p {
     font-size: 16px; font-weight: 700; }
.st-key-bi-links-how [data-testid="stExpanderDetails"] {
     padding: 16px 22px 16px !important; }
.st-key-bi-links-how .bi-text { color: #5E655F; font-size: 14px; }
/* The Activity switch: the chosen view in leaf green. */
.st-key-activity_view [role="radiogroup"] > label:has(input:checked) {
     background: #2F6B3F !important; }
.bi-side p { font-size: 14px; line-height: 1.45; margin: 0; }
/* The Overview's side panels are 279 px wide, because 280
   wrapped "more likely than in an average basket"; the right
   padding allows for that pixel. */
[class*="st-key-bi-box-"] .bi-side { padding-right: 16px; }
.bi-side p.bi-hint { font-size: 12.5px; }
/* The Overview's five totals as tiles. */
.bi-tiles { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px;
     margin-top: 8px; }
.bi-tile { background: #FFFFFF; border-radius: 20px; padding: 16px 18px;
     height: 92px; box-sizing: border-box; }
.bi-tile .lab { display: block; font-size: 13px; font-weight: 600;
     color: #5E655F; }
.bi-tile .val { display: block; font-size: 32px; font-weight: 700;
     color: #1F2A24; letter-spacing: -.02em; line-height: 39px;
     margin-top: 2px; }
/* Records: the tables sit straight on the white panel, with no frame. */
.st-key-bi-box-records [data-testid="stDataFrame"] > div,
.st-key-bi-box-lines [data-testid="stDataFrame"] > div {
     border: none !important; }
.st-key-bi-box-records [data-testid="stElementToolbar"],
.st-key-bi-box-lines [data-testid="stElementToolbar"] { display: none; }
/* Records: the Baskets / Basket lines switch drawn like the tabs, and
   the search box on the right. */
.st-key-bi-records-row { margin-top: -6px; }
.st-key-dataset_details [role="radiogroup"] { background: #FBF6EC;
     border-radius: 999px; padding: 3px; gap: 0; flex-wrap: nowrap; }
.st-key-dataset_details [role="radiogroup"] > label { margin: 0;
     padding: 5px 13px; border-radius: 999px; cursor: pointer; }
.st-key-dataset_details [role="radiogroup"] > label > div:last-child {
     padding: 0; margin: 0; }
.st-key-dataset_details [role="radiogroup"] > label p { font-weight: 700;
     color: #5E655F; font-size: 12.5px; margin: 0; white-space: pre; }
.st-key-dataset_details [role="radiogroup"] > label:has(input:checked) {
     background: #2F6B3F !important; }
.st-key-dataset_details [role="radiogroup"] > label:has(input:checked) p {
     color: #FFFFFF; }
.st-key-records_view [role="radiogroup"] { background: #FFFFFF;
     border-radius: 999px; padding: 4px; gap: 0; flex-wrap: nowrap; }
.st-key-records_view [role="radiogroup"] > label { margin: 0;
     padding: 9px 20px; border-radius: 999px; cursor: pointer; }
.st-key-records_view [role="radiogroup"] > label > div:first-child,
.st-key-dataset_details [role="radiogroup"] > label > div:first-child {
     display: none; }
.st-key-records_view [role="radiogroup"] > label > div:last-child {
     padding: 0; margin: 0; }
.st-key-records_view [role="radiogroup"] > label p { margin: 0;
     line-height: 1.2; }
.st-key-records_view [role="radiogroup"] > label p { font-weight: 700;
     color: #5E655F; font-size: 14px; }
.st-key-records_view [role="radiogroup"] > label:has(input:checked) {
     background: #2F6B3F; }
.st-key-records_view [role="radiogroup"] > label:has(input:checked) p {
     color: #FFFFFF; }
.st-key-records_search [data-baseweb="select"] > div {
     background: #FFFFFF; border: 2px solid #E6DFD0; border-radius: 999px;
     min-height: 44px; padding-left: 8px; }
/* The chosen basket: its code smaller than a count, and Update, Delete
   and Close on one line. */
.st-key-bi-sidebox-basket .bi-n { font-size: 22px; }
.st-key-bi-sidebox-basket [data-testid="stHorizontalBlock"],
.st-key-bi-sidebox-basket .stHorizontalBlock { flex-wrap: nowrap; gap: 6px; }
.st-key-bi-sidebox-basket button { padding: 4px 10px; min-height: 0; }
.st-key-bi-sidebox-basket button p { font-size: 13px; }
/* The green "Filter the page by ..." button under a description. */
.bi-filter-gap { height: 6px; }
/* A page's main button sits at the right end of the title row. */
.st-key-bi-header-action { align-items: flex-end; }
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
            RecordsPage(log, export, basket_repository, filters, form,
                        input_validator),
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
        style = self._current_menu_style(current_page.title)
        if style != "":
            st.html(style)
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
            # The item whose links the Item links page shows, or None for
            # its overview of every item.
            st.session_state["links_shown"] = None
            # What the Overview remembers: the bar chosen on each of its
            # charts, and a new number for a chart each time one of its
            # clicks has been applied (see OverviewPage._clickable).
            st.session_state["overview_chosen"] = {}
            st.session_state["overview_versions"] = {}
            # The same for the Statistics page's charts.
            st.session_state["statistics_chosen"] = {}
            st.session_state["statistics_versions"] = {}
            # The same for the Item links page's charts.
            st.session_state["links_chosen"] = {}
            st.session_state["links_versions"] = {}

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

    def _current_menu_style(self, title):
        """Return the CSS that marks the menu holding the page open, such
        as Manage data on Records: dark words on a
        soft cream pill. Streamlit marks only a page
        with no menu (Overview) as the one open. Empty for such a page."""
        place = 0
        for heading, titles in self.PAGE_GROUPS:
            if heading == "":
                place = place + len(titles)
        for heading, titles in self.PAGE_GROUPS:
            if heading == "":
                continue
            place = place + 1
            if title in titles:
                found = (":nth-child(" + str(place) + ") > [aria-haspopup] > "
                         '[data-testid="stTopNavSection"]')
                return ("<style>" + found + " { background: #F1ECE2 "
                        "!important; } " + found + " span, " + found
                        + " span::before, " + found + " svg { color: #1F2A24 "
                        "!important; }</style>")
        return ""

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

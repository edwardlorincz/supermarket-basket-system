"""Tests for the pages, through Streamlit's own testing tool (AppTest).

Run from the Project folder with:  python -m unittest

AppTest runs a page without a browser: a test can read what the page
drew and press its buttons (Streamlit, 2026a). Each test gets its own
temporary folder with its own database and activity log; the first run
loads the real dataset into it, as the program does on its first start.
Every page is opened, and the main thing a manager does on it is done
through the screen.
"""

import base64
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from streamlit.proto.WidgetStates_pb2 import WidgetState
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Selectbox

from basket_system.basket_repository import BasketRepository
from basket_system.database_manager import DatabaseManager
from basket_system.filter import Filter
from basket_system.pages.screen_part import ScreenPart
from basket_system.pages.sql_page import SqlPage
from basket_system.statistics_queries import StatisticsQueries


def page_script(folder, title, date_format):
    """Make the system's objects around folder and draw one page.

    AppTest runs this function as if it were the program's own script,
    so everything it needs is imported inside it. It builds the same
    objects main.py does, but with the database and log in folder.
    date_format is None to use the one in settings.ini, or another
    format to see what a wrong setting does.

    Four titles are not pages but pop-ups: "Add form", "Update form"
    and "Delete pop-up" on the Records page, and "Upload pop-up" on the
    Dataset page, which is given the file upload.csv in folder as if it
    had been uploaded (AppTest cannot upload a file). In the program a
    pop-up redraws on its own when a button in it is pressed; AppTest
    always reruns the whole script, so here the pop-up's contents are
    drawn on every run instead, for the first basket in the table.
    """
    import os

    import streamlit as st

    from basket_system.activity_logger import ActivityLogger
    from basket_system.algorithm_service import AlgorithmService
    from basket_system.basket_analytics import BasketAnalytics
    from basket_system.basket_repository import BasketRepository
    from basket_system.data_cleaner import DataCleaner
    from basket_system.data_loader import DataLoader
    from basket_system.database_manager import DatabaseManager
    from basket_system.filter import Filter
    from basket_system.input_validator import InputValidator
    from basket_system.report_exporter import ReportExporter
    from basket_system.settings import Settings
    from basket_system.statistics_queries import StatisticsQueries
    from basket_system.user_interface import UserInterface
    from basket_system.visualisation_service import VisualisationService

    settings = Settings("settings.ini")
    if date_format is None:
        date_format = settings.date_format
    DatabaseManager.forget_instance()
    manager = DatabaseManager.get_instance(os.path.join(folder, "test.db"))
    validator = InputValidator()
    repository = BasketRepository(manager)
    logger = ActivityLogger(os.path.join(folder, "activity.log"))
    repository.subscribe(logger)
    queries = StatisticsQueries(manager)
    analytics = BasketAnalytics(queries, validator)
    algorithms = AlgorithmService(repository, queries, validator, settings)
    interface = UserInterface(
        settings, DataLoader(settings.dataset_path), validator,
        DataCleaner(validator, date_format), repository, logger,
        analytics, algorithms, VisualisationService(),
        ReportExporter(analytics, algorithms, repository),
    )
    interface._start_session()
    records = interface._pages["Records"]
    if title in ["Update form", "Delete pop-up"]:
        if "test_basket" not in st.session_state:
            st.session_state["test_basket"] = repository.find_baskets(
                Filter())[0]
        basket = st.session_state["test_basket"]
    if title == "Add form":
        if "test_code" not in st.session_state:
            st.session_state["test_code"] = records._form._prepare(None)[1]
        records._form._basket_form(st.session_state["test_code"])
    elif title == "Update form":
        if "test_code" not in st.session_state:
            st.session_state["test_code"] = records._form._prepare(basket)[1]
        records._form._basket_form(st.session_state["test_code"])
    elif title == "Delete pop-up":
        records._delete_pop_up(basket)
    elif title == "Find a query pop-up":
        # The SQL page's pop-up, drawn above the page itself.
        interface._pages["SQL queries"]._find_pop_up()
        interface._pages["SQL queries"].draw()
    elif title == "Records search":
        # Text typed into the Records search box, which AppTest cannot
        # type: put where the box keeps it, then its callback is run.
        if st.session_state.get("test_typed") is not None:
            st.session_state["records_search"] = st.session_state["test_typed"]
            st.session_state["test_typed"] = None
            records._searched()
        records.draw()
    elif title == "Upload pop-up":
        with open(os.path.join(folder, "upload.csv"), "rb") as file:
            content = file.read()
        interface._dataset_page._upload_pop_up("my-baskets.csv", content)
    else:
        interface._pages[title].draw()


def shown(text):
    """Return text as the browser shows it: a backslash before a mark,
    and the zero-width space and word joiner (ScreenPart._plain), are not
    seen."""
    result = ""
    escaped = False
    for character in text:
        if character == "\\" and not escaped:
            escaped = True
            continue
        escaped = False
        if character not in "\u200b\u2060":
            result = result + character
    return result


class PageTestCase(unittest.TestCase):
    """Gives each test a temporary folder and a way to open a page."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        DatabaseManager.forget_instance()

    def tearDown(self):
        DatabaseManager.forget_instance()
        self.folder.cleanup()

    def open(self, title, date_format=None):
        """Open the page called title and return the AppTest.

        date_format is left out to use the one in settings.ini.
        """
        app = AppTest.from_function(
            page_script, args=(self.folder.name, title, date_format),
            default_timeout=60,
        )
        return app.run()

    def repository(self):
        """Return a repository on the test's own database."""
        return BasketRepository(DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        ))

    def queries(self):
        """Return the statistics queries on the test's own database."""
        return StatisticsQueries(DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        ))

    def no_errors(self, app):
        """Check the page raised nothing and showed no error box."""
        self.assertEqual([item.value for item in app.exception], [])
        self.assertEqual([item.value for item in app.error], [])

    def button(self, app, label):
        """Return the one button with this label."""
        found = [item for item in app.button if item.label == label]
        self.assertEqual(len(found), 1, label)
        return found[0]

    def widget(self, widgets, start, ending):
        """Return the one widget whose key starts with start ("form_" or
        "filters_") and ends with ending."""
        found = [item for item in widgets
                 if item.key is not None and item.key.startswith(start)
                 and item.key.endswith(ending)]
        self.assertEqual(len(found), 1, ending)
        return found[0]

    def metrics(self, app):
        """Return the page's tiles as {label: value}."""
        tiles = {}
        for item in app.metric:
            tiles[item.label] = item.value
        return tiles

    def log_counts(self, app):
        """Return the Activity log side panel's counts as {kind: value}."""
        found = {}
        for item in app.get("html"):
            for label, value in re.findall(
                    r'data-kind="([^"]+)"><span>[^<]*</span><b>([^<]+)</b>',
                    item.proto.body):
                found[label] = value
        return found

    def steps(self, app):
        """Return the Dataset page's four steps as {label: value}."""
        found = {}
        for item in app.get("html"):
            for label, value in re.findall(
                    r'data-label="([^"]+)"><div class="bi-k">[^<]*</div>'
                    r'<b>([^<]+)</b>', item.proto.body):
                found[label] = value
        return found

    def select_first_basket(self, app):
        """Click the first row of the Records table (its hidden
        button)."""
        code = self.repository().find_baskets(Filter())[0]["basket_code"]
        return [item for item in app.button
                if item.key == "rec_open_" + code][0].click()

    def basket_rows(self, app):
        """Return the Records rows shown, each as its cells' text."""
        rows = []
        for item in app.get("html"):
            body = item.proto.body
            if body.startswith('<div class="bi-rec') and (
                    "bi-rec-head" not in body):
                cells = body.split("<span")[1:]
                rows.append([cell.split(">", 1)[1].split("</span>")[0]
                             for cell in cells[:4]])
        return rows

    def line_rows(self, app):
        """Return the Basket lines rows shown, each as its cells' text."""
        for item in app.get("html"):
            body = item.proto.body
            if body.startswith('<div class="bi-tablebox">'):
                rows = []
                for row in body.split("<tr>")[2:]:
                    rows.append([cell.split(">", 1)[1].split("</td>")[0]
                                 for cell in row.split("<td")[1:]])
                return rows
        return []


class TestEmptiedDatabase(PageTestCase):
    """A database the user has emptied stays empty in a new session."""

    def test_deleting_every_basket_is_not_undone(self):
        self.open("Overview")
        repository = self.repository()
        for basket in repository.find_baskets(Filter()):
            repository.delete_basket(basket["basket_code"])
        app = self.open("Records")
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 0)
        self.assertEqual([item.value for item in app.info],
                         ["There are no baskets in the database."])

    def test_a_database_file_deleted_while_running_is_made_again(self):
        self.open("Overview")
        os.remove(os.path.join(self.folder.name, "test.db"))
        # The same running program: the manager is not made again.
        repository = BasketRepository(DatabaseManager.get_instance())
        self.assertEqual(repository.count_baskets(), 0)

    def test_a_reload_into_a_new_database_file_is_logged(self):
        # The same load line twice is right when it really happened
        # twice: the second time into a new database file.
        self.open("Overview")
        os.remove(os.path.join(self.folder.name, "test.db"))
        DatabaseManager.forget_instance()
        self.open("Overview")
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, encoding="utf-8") as file:
            self.assertEqual(file.read().count("Dataset loaded"), 2)

    def test_a_database_folder_deleted_while_running_is_made_again(self):
        DatabaseManager.forget_instance()
        folder = os.path.join(self.folder.name, "gone")
        manager = DatabaseManager.get_instance(
            os.path.join(folder, "test.db"))
        os.remove(os.path.join(folder, "test.db"))
        os.rmdir(folder)
        self.assertEqual(BasketRepository(manager).count_baskets(), 0)
        DatabaseManager.forget_instance()

    def test_an_empty_dataset_file_is_logged_once(self):
        # A wrong date format leaves the database empty, so every new
        # session is a first start; the failed load is logged once.
        for _ in range(3):
            DatabaseManager.forget_instance()
            self.open("Overview", "%Y/%m/%d")
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, encoding="utf-8") as file:
            self.assertEqual(file.read().count("Dataset load failed"), 1)

    def test_a_new_database_file_is_loaded_even_with_an_old_log(self):
        # The log says the dataset was loaded once, but the database
        # file is new (no baskets and no members): load it again.
        self.open("Overview")
        os.remove(os.path.join(self.folder.name, "test.db"))
        DatabaseManager.forget_instance()
        app = self.open("Overview")
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_filtered_item_that_is_gone_stays_applied(self):
        app = self.open("Records")
        app.session_state["filter"] = Filter(item="whole milk",
                                             member_number=1808)
        app = app.run()
        repository = self.repository()
        for basket in repository.find_baskets(Filter(item="whole milk")):
            repository.delete_basket(basket["basket_code"])
        app = app.run()
        self.no_errors(app)
        self.assertEqual(
            self.widget(app.selectbox, "filters_", "_item").value,
            "whole milk")


class TestEveryPageDraws(PageTestCase):
    """Each page opens with the real dataset, shows no error, and shows
    its own title and main content."""

    def test_overview(self):
        app = self.open("Overview")
        self.no_errors(app)
        self.assertTrue("Overview" in app.title[0].value)
        # The five totals, drawn as tiles.
        text = " ".join(item.proto.body for item in app.get("html"))
        tiles = dict(re.findall(r'<span class="lab">([^<]+)</span>'
                                r'<span class="val">([^<]+)</span>', text))
        self.assertEqual(tiles, {
            "Records": "38,765", "Basket lines": "38,006",
            "Members": "3,898", "Items": "167", "Baskets": "14,963",
        })

    def test_statistics(self):
        app = self.open("Statistics")
        self.no_errors(app)
        self.assertTrue("Statistics" in app.title[0].value)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Counting 14,963 baskets from 3,898 members"
                        in text)

    def test_statistics_explains_the_balanced_tree(self):
        app = self.open("Statistics")
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("This tree holds <b>132 different counts in 8 "
                        "levels</b>, the fewest possible." in text)
        self.assertTrue("it would need 132 levels and work like a list"
                        in text)
        # The drawing of the top five levels.
        self.assertTrue('alt="The top of the search tree"' in text)
        captions = [item.value for item in app.caption]
        self.assertTrue("The top 5 levels of the tree. Each number is a "
                        "basket count." in captions)

    def test_item_links(self):
        # It opens on the overview of every item, not on one item.
        app = self.open("Item links")
        self.no_errors(app)
        self.assertTrue("Item links" in app.title[0].value)
        self.assertIsNone(app.session_state["links_shown"])
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Items with the most strong links<" in text)
        self.assertTrue(">Pairs bought together most often<" in text)

    def test_item_links_shows_the_most_connected_items(self):
        app = self.open("Item links")
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        # sausage leads with 9 strong links; 62 items have none.
        self.assertTrue("<td>sausage</td><td class=\"n\">9</td>" in text)
        self.assertTrue("62 of 167" in text)

    def test_sql_queries(self):
        app = self.open("SQL queries")
        self.no_errors(app)
        self.assertTrue("SQL queries" in app.title[0].value)
        self.assertEqual(app.text_area(key="sql_text").label, "Query")
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Write a SELECT query<" in text)
        self.assertTrue("Read only" in text)

    def test_records(self):
        app = self.open("Records")
        self.no_errors(app)
        self.assertTrue("Records" in app.title[0].value)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("<b>14,963</b> baskets from <b>3,898</b> members."
                        in text)
        self.assertTrue(">Newest baskets first<" in text)
        # Ten rows at first, newest first.
        rows = self.basket_rows(app)
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[0][2], "2015-12-30")

    def test_dataset(self):
        app = self.open("Dataset")
        self.no_errors(app)
        self.assertTrue("Dataset" in app.title[0].value)
        tiles = self.steps(app)
        self.assertEqual(tiles["Rows in the file"], "38,765")
        self.assertEqual(tiles["Basket lines kept"], "38,006")
        # No green message on a normal visit.
        self.assertEqual([item.value for item in app.success], [])

    def test_export(self):
        app = self.open("Export")
        self.no_errors(app)
        self.assertTrue("Export" in app.title[0].value)
        self.assertTrue(len(app.get("download_button")) >= 1)

    def test_export_offers_the_data_for_ai_tools(self):
        app = self.open("Export")
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Every basket, ready for AI tools<" in text)
        helps = []
        for button in app.get("download_button"):
            helps.append(button.proto.help)
        self.assertTrue("Baskets as lists (CSV)" in helps)
        self.assertTrue("Baskets as a table (CSV)" in helps)

    def test_activity_log(self):
        app = self.open("Activity log")
        self.no_errors(app)
        self.assertTrue("Activity log" in app.title[0].value)
        # The first start loaded the dataset, and the log says so.
        self.assertEqual(self.log_counts(app)["Loads and resets"], "1")


class TestStatisticsSections(PageTestCase):
    """The Statistics page: sections
    with a side panel, Rows to show up to every row, the basket range,
    choosing a bar, the Filter button, and a filter said in words."""

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def first_table_rows(self, app):
        """Return the lines of the page's first table, as lists of cells
        (the tables are drawn as HTML)."""
        for item in app.get("html"):
            body = item.proto.body
            if body.startswith('<div class="bi-tablebox">'):
                lines = []
                for line in body.split("<tr>")[1:]:
                    if "<th" in line:
                        continue
                    cells = []
                    for cell in line.split("<td")[1:]:
                        cells.append(cell.split(">", 1)[1].split("</td>")[0])
                    lines.append(cells)
                return lines
        return []

    def click(self, app, chart, label):
        """Put a click on one of the page's charts where Streamlit keeps
        it (AppTest cannot click a chart), and run the page."""
        [item for item in app.button
         if item.key is not None
         and item.key.startswith("statistics_" + chart + "_bar_")
         and item.label == "Choose " + label][0].click()
        return app.run()

    def test_every_tab_draws_its_sections(self):
        app = self.open("Statistics")
        self.no_errors(app)
        text = self.html(app)
        for title in ["Most purchased items", "Least purchased items",
                      "How the ranking works", "Most active members",
                      "Baskets per member", "Repeat purchases",
                      "Basket sizes", "Baskets per month"]:
            self.assertTrue(">" + title + "<" in text, title)
        self.assertTrue("whole milk · 2,363" in text)
        # The Activity section switches between its three views.
        for view, title in [("Day", "Baskets per day"),
                            ("Compare years", "Years compared")]:
            app.radio(key="activity_view").set_value(view).run()
            self.no_errors(app)
            self.assertTrue(">" + title + "<" in self.html(app), title)

    def test_more_than_twenty_rows_can_be_shown(self):
        app = self.open("Statistics")
        app.number_input(key="items_rows").set_value(30).run()
        self.no_errors(app)
        lines = self.first_table_rows(app)
        self.assertEqual(len(lines), 30)
        # Plain table, numbers with commas.
        self.assertEqual(lines[0][:2], ["whole milk", "2,363"])

    def test_all_shows_every_item(self):
        app = self.open("Statistics")
        [item for item in app.button
         if item.key == "items_rows_all"][0].click().run()
        self.no_errors(app)
        self.assertEqual(app.number_input(key="items_rows").value, 167)

    def test_a_range_shows_only_those_items_and_clears(self):
        app = self.open("Statistics")
        app.number_input(key="items_fewest").set_value(100).run()
        app.number_input(key="items_most").set_value(200).run()
        self.no_errors(app)
        self.assertTrue("of 21 items" in self.html(app))
        self.button(app, "Clear").click().run()
        self.assertIsNone(app.number_input(key="items_fewest").value)
        self.assertTrue("of 167 items" in self.html(app))

    def test_a_backwards_range_says_why(self):
        app = self.open("Statistics")
        app.number_input(key="items_fewest").set_value(200).run()
        app.number_input(key="items_most").set_value(100).run()
        self.assertEqual([item.value for item in app.exception], [])
        self.assertTrue("must not be bigger" in app.error[0].value)

    def test_a_chosen_item_is_described_and_can_filter_the_page(self):
        app = self.open("Statistics")
        self.click(app, "most", "whole milk")
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("1 of 167" in text)
        # The return rate to one decimal place, as on the Overview.
        self.assertTrue("459 · 25.7%" in text)
        # The three items it is most often bought with, as rows, and
        # the buttons inside the same cream box.
        self.assertTrue('<div class="bi-sub">Most often bought with</div>'
                        '<div class="bi-row"><span>other vegetables</span>'
                        '<b>222</b></div>' in text)
        self.assertEqual(
            [item.label for item in app.button
             if item.label.startswith("Filter by")],
            ["Filter by whole milk"])
        self.button(app, "Filter by whole milk").click().run()
        self.assertEqual(app.session_state["filter"].item, "whole milk")
        self.assertTrue("Showing only the 2,363 baskets that contain whole "
                        "milk, from 1,786 members" in self.html(app))
        self.assertTrue(">Bought with whole milk<" in self.html(app))
        # Salad dressing is in 6 of 14,963 baskets: "under 0.1%" in the
        # share of all baskets, as on the unfiltered tab, never "0.0%".
        self.assertFalse("0.0%" in self.html(app))

    def test_one_item_chosen_on_two_charts_does_not_crash(self):
        # Whole milk chosen on Items and on Repeat purchases gives two
        # "Filter by whole milk" buttons; each needs its own key.
        app = self.open("Statistics")
        self.click(app, "most", "whole milk")
        self.click(app, "repeat", "whole milk")
        self.no_errors(app)
        self.assertEqual(
            [item.label for item in app.button
             if item.label == "Filter by whole milk"],
            ["Filter by whole milk", "Filter by whole milk"])

    def test_a_chosen_member_can_filter_the_page(self):
        app = self.open("Statistics")
        self.click(app, "members", "3737")
        self.no_errors(app)
        self.assertTrue("Member 3737" in self.html(app))
        self.button(app, "Filter by member 3737").click().run()
        self.assertEqual(app.session_state["filter"].member_number, 3737)

    def test_a_chosen_size_and_month_filter_the_page(self):
        app = self.open("Statistics")
        self.click(app, "sizes", "2")
        self.assertTrue("Members with a basket this size" in self.html(app))
        self.button(app, "Filter by 2-item baskets").click().run()
        chosen = app.session_state["filter"]
        self.assertEqual((chosen.smallest_basket, chosen.largest_basket),
                         (2, 2))
        app.session_state["filter"] = Filter()
        app.run()
        self.click(app, "months", "2014-05")
        self.assertTrue("88 above the monthly average of 623"
                        in self.html(app))
        self.button(app, "Filter by May 2014").click().run()
        chosen = app.session_state["filter"]
        self.assertEqual((chosen.month, chosen.year), (5, 2014))


class TestSqlPage(PageTestCase):
    """The SQL page: the Find a query
    pop-up, the query builder, the tables read and the result panel."""

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def test_the_query_box_numbers_its_lines(self):
        # The query box's line numbers, drawn behind
        # the text, one for each line of the query.
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input(
            "SELECT name\nFROM items\nLIMIT 5").run()
        self.no_errors(app)
        style = [item.proto.body for item in app.get("html")
                 if "st-key-sql_text textarea" in item.proto.body][0]
        encoded = style.split("base64,")[1].split('"')[0]
        numbers = base64.b64decode(encoded).decode("utf-8")
        self.assertTrue('>3</text>' in numbers)
        self.assertFalse('>4</text>' in numbers)
        self.assertTrue("Read only" in self.html(app))
        self.assertTrue("on <b>14,963</b> baskets" in self.html(app))

    def test_the_pop_up_searches_and_previews(self):
        app = self.open("Find a query pop-up")
        app.text_input(key="sql_find").input("milk").run()
        self.assertEqual(app.radio(key="sql_pick").options,
                         ["Items bought with whole milk"])
        self.assertTrue("WHERE items.name = 'whole milk'"
                        in app.code[0].value)
        app.text_input(key="sql_find").input("prices").run()
        self.assertTrue(app.info[0].value.startswith(
            "No ready-made query matches"))

    def test_use_this_query_fills_the_box_and_names_it(self):
        app = self.open("Find a query pop-up")
        app.radio(key="sql_pick").set_value("Average basket size").run()
        app = self.button(app, "Use this query").click().run()
        self.no_errors(app)
        self.assertEqual(app.text_area(key="sql_text").value,
                         SqlPage.EXAMPLE_QUERIES["Average basket size"])
        text = self.html(app)
        self.assertTrue(">Ready-made query<" in text)
        self.assertTrue(">Average basket size<" in text)
        # The tables it reads are marked.
        self.assertTrue('<div class="bi-tl on"><code>basket_items</code>'
                        in text)
        self.assertTrue('<div class="bi-tl"><code>members</code>' in text)
        # An edit is said.
        app.text_area(key="sql_text").input(
            SqlPage.EXAMPLE_QUERIES["Average basket size"] + " ").run()
        self.assertTrue(">Ready-made query · edited<" in self.html(app))

    def test_the_builder_writes_and_runs_a_query(self):
        app = self.open("SQL queries")
        self.button(app, "Build a query").click().run()
        self.no_errors(app)
        query = app.text_area(key="sql_text").value
        self.assertTrue(query.startswith(
            "SELECT items.name, COUNT(DISTINCT transactions.id) AS baskets"))
        self.assertTrue("Counts baskets for each item, highest first, "
                        "top 10." in self.html(app))
        # Each choice has its line under it.
        self.assertEqual(list(app.radio(key="qb_count").proto.captions),
                         ["How many shopping trips",
                          "Total quantity, repeats included",
                          "How many different shoppers"])
        app.radio(key="qb_group").set_value("Total only").run()
        app.radio(key="qb_only").set_value("One year").run()
        app.radio(key="qb_year").set_value("2014").run()
        self.assertTrue(">Built with the query builder<" in self.html(app))
        app = self.button(app, "Run query").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["sql_result"]["rows"], [(7981,)])

    def test_the_query_box_grows_to_show_every_line(self):
        # A built query with a WHERE line has 9 lines; the box grows so
        # LIMIT 10 is not hidden under its bottom edge.
        app = self.open("SQL queries")
        self.button(app, "Build a query").click().run()
        short = app.text_area(key="sql_text").value
        self.assertEqual(len(short.split("\n")), 8)
        app.radio(key="qb_only").set_value("One year").run()
        app.radio(key="qb_year").set_value("2015").run()
        self.no_errors(app)
        long = app.text_area(key="sql_text").value
        self.assertEqual(len(long.split("\n")), 9)
        self.assertTrue(long.endswith("LIMIT 10"))
        # AppTest does not report a box's height, so ask the page what
        # height it gives each query: every line fits, and an empty box
        # keeps its 192 px.
        from basket_system.pages.sql_page import SqlPage
        self.assertEqual(SqlPage._box_height(SqlPage, ""), 192)
        self.assertTrue(SqlPage._box_height(SqlPage, short)
                        >= 12 * 2 + 8 * 21.6)
        self.assertTrue(SqlPage._box_height(SqlPage, long)
                        >= 12 * 2 + 9 * 21.6)

    def test_the_builder_says_why_it_cannot_write_a_query(self):
        app = self.open("SQL queries")
        self.button(app, "Build a query").click().run()
        app.radio(key="qb_group").set_value("Member").run()
        app.radio(key="qb_count").set_value("Members").run()
        self.assertTrue(app.error[0].value.startswith(
            "Counting members for each member"))

    def test_a_long_result_shows_ten_rows_and_all(self):
        app = self.open("Find a query pop-up")
        app.radio(key="sql_pick").set_value("Baskets on each day").run()
        app = self.button(app, "Use and run ▶").click().run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("10 of 728" in text)
        [item for item in app.button
         if item.key == "sql_rows_all"][0].click().run()
        self.assertTrue("728 of 728" in self.html(app))

    def test_clear_empties_the_box(self):
        app = self.open("Find a query pop-up")
        app = self.button(app, "Use this query").click().run()
        self.button(app, "Clear").click().run()
        self.assertEqual(app.text_area(key="sql_text").value, "")
        self.assertTrue(">Write a SELECT query<" in self.html(app))


class TestExportSections(PageTestCase):
    """The Export page's section filter: sections left out of the Excel
    file, their chips, and one section offered as CSV."""

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def excel_label(self, app):
        """Return the label of the Download Excel button."""
        for item in app.get("download_button"):
            if item.proto.label.startswith("Download Excel"):
                return item.proto.label
        return None

    def test_the_preview_lays_out_each_section(self):
        # Items, Item associations and Years compared
        # take the full width with their first 6 rows; a long section
        # shows 8; shares in any "%" column have a % sign.
        app = self.open("Export")
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue('<div class="bi-sheet-s wide" id="bi-sec-3">'
                        in text)
        self.assertTrue("+ 161 more rows in the file" in text)
        self.assertTrue("+ 12 more rows in the file" in text)
        self.assertTrue('<td class="n">1.5%</td>' in text)

    def test_every_section_at_first(self):
        app = self.open("Export")
        self.no_errors(app)
        self.assertEqual(self.excel_label(app), "Download Excel · 11 sheets")
        self.assertTrue(">Full report<" in self.html(app))
        self.assertTrue("<b>11 of 11</b>" in self.html(app))

    def test_unticking_leaves_a_section_out(self):
        app = self.open("Export")
        app.checkbox(key="export_tick_Items").uncheck().run()
        self.no_errors(app)
        self.assertEqual(self.excel_label(app), "Download Excel · 10 sheets")
        self.assertTrue(">Full report without 1 section<" in self.html(app))
        self.assertFalse('href="#bi-sec-3"' in self.html(app))
        chip = [item for item in app.button
                if item.key == "export_chip_Items"][0]
        self.assertEqual(chip.label, "Without Items")
        chip.click().run()
        self.assertEqual(self.excel_label(app), "Download Excel · 11 sheets")
        self.assertTrue(app.checkbox(key="export_tick_Items").value)

    def test_remove_group_and_clear_filters(self):
        app = self.open("Export")
        [item for item in app.button
         if item.key == "export_remove_links"][0].click().run()
        self.assertEqual(self.excel_label(app), "Download Excel · 9 sheets")
        [item for item in app.button
         if item.key == "export_chips_clear"][0].click().run()
        self.assertEqual(self.excel_label(app), "Download Excel · 11 sheets")

    def test_one_section_is_offered_as_csv(self):
        app = self.open("Export")
        # Every section but Most connected items left out.
        app.session_state["export_left_out"] = [
            "Totals", "Key findings", "Items", "Most active members",
            "Baskets per member", "Basket sizes", "Baskets per month",
            "Years compared", "Repeat purchases", "Item associations"]
        app = app.run()
        self.no_errors(app)
        labels = [item.proto.label for item in app.get("download_button")]
        self.assertTrue("Download it as CSV" in labels)
        self.assertEqual(self.excel_label(app), "Download Excel · 1 sheet")

    def test_nothing_chosen_makes_no_file(self):
        app = self.open("Export")
        app.session_state["export_left_out"] = [
            "Totals", "Key findings", "Items", "Most active members",
            "Baskets per member", "Basket sizes", "Baskets per month",
            "Years compared", "Repeat purchases", "Item associations",
            "Most connected items"]
        app = app.run()
        self.no_errors(app)
        self.assertEqual(self.excel_label(app), None)
        self.assertTrue(app.info[0].value.startswith(
            "Every section is left out."))


class TestActivityLogPage(PageTestCase):
    """The Activity log: the timeline by
    day, the kinds filter, the period switch and search (both new, and
    declared), and an entry shown in full."""

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def write_log(self, lines):
        """Put these lines (time, action, detail) after the log's own."""
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, "a", encoding="utf-8") as file:
            for when, action, detail in lines:
                file.write(when + " | " + action + " | " + detail + "\n")

    def rows(self, app):
        """Return the timeline's rows: (time, action)."""
        return re.findall(r'<div class="bi-log[^"]*"><span>([^<]+)</span>'
                          r'<b>([^<]+)</b>', self.html(app))

    def test_the_timeline_is_grouped_by_day(self):
        app = self.open("Activity log")
        self.no_errors(app)
        self.assertTrue('<div class="bi-log-day">Today <small>'
                        in self.html(app))
        self.assertEqual([row[1] for row in self.rows(app)],
                         ["Dataset loaded"])
        self.assertTrue("<b>1</b> entry in the last 30 days" in
                        self.html(app))

    def test_the_period_switch_and_all_time(self):
        self.open("Overview")
        self.write_log([("2020-01-02 10:00:00", "Exported", "old.csv")])
        app = self.open("Activity log")
        # The 2020 line is newest in the file but outside 30 days.
        self.assertFalse("old.csv" in self.html(app))
        app.radio(key="log_period").set_value("All time").run()
        self.assertTrue("old.csv" in self.html(app))
        self.assertTrue(">Everything logged<" in self.html(app))

    def test_an_empty_period_offers_all_time(self):
        self.open("Overview")
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, "w", encoding="utf-8") as file:
            file.write("2020-01-02 10:00:00 | Exported | old.csv\n")
        app = self.open("Activity log")
        app.radio(key="log_period").set_value("Last 7 days").run()
        self.assertTrue("Nothing was logged in the last 7 days." in
                        [item.value for item in app.markdown])
        app = self.button(app, "Show all time").click().run()
        self.assertTrue("old.csv" in self.html(app))

    def test_kinds_and_search_narrow_the_list(self):
        self.open("Overview")
        self.write_log([
            (date.today().strftime("%Y-%m-%d") + " 09:00:00",
             "SQL query run", "SELECT 1 FROM items (1 row)"),
            (date.today().strftime("%Y-%m-%d") + " 09:05:00",
             "Exported", "items.csv"),
        ])
        app = self.open("Activity log")
        app.checkbox(key="log_tick_SQL queries").check().run()
        self.assertEqual([row[1] for row in self.rows(app)],
                         ["SQL query run"])
        self.assertTrue("Showing only <b>1</b> of the 3 entries in the last "
                        "30 days: SQL queries." in self.html(app))
        [item for item in app.button
         if item.key == "log_chip_SQL queries"][0].click().run()
        app.text_input(key="log_search").input("items.csv").run()
        self.assertEqual([row[1] for row in self.rows(app)], ["Exported"])
        [item for item in app.button
         if item.key == "log_chip_search"][0].click().run()
        self.assertEqual(len(self.rows(app)), 3)

    def test_an_entry_is_shown_in_full(self):
        self.open("Overview")
        query = ("SELECT items.name, COUNT(*) AS baskets FROM basket_items "
                 "INNER JOIN items ON items.id = basket_items.item_id "
                 "GROUP BY items.name ORDER BY baskets DESC LIMIT 10")
        self.write_log([(date.today().strftime("%Y-%m-%d") + " 09:00:07",
                         "SQL query run", query + " (10 rows)")])
        app = self.open("Activity log")
        [item for item in app.button
         if item.key == "log_open_0"][0].click().run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue('<div class="bi-log on">' in text)
        self.assertTrue(":07</b>" in text)
        self.assertTrue("<span>Rows returned</span><b>10</b>" in text)
        self.assertTrue("\nINNER JOIN items" in text)
        self.assertTrue("LIMIT 10</pre>" in text)
        [item for item in app.button
         if item.key == "log_close"][0].click().run()
        self.assertTrue(">What is logged<" in self.html(app))


class TestOverview(PageTestCase):
    """The Overview: six finding
    cards, the totals, and a section per finding whose side panel
    describes the whole chart or the bar chosen on it."""

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def test_the_six_cards_say_the_six_findings(self):
        app = self.open("Overview")
        self.no_errors(app)
        text = self.html(app)
        for said in ["1 in 6", "Whole milk is in 2,363 of 14,963 baskets.",
                     "711", "baskets in May 2014, the busiest month",
                     "−12.5%", "7,981 baskets in 2014 fell to 6,982 in "
                     "2015.", "2 items", "10,012 baskets, two in every three, "
                     "hold exactly two items.", "14.7×", "Seasonal products "
                     "and soups go together", "459", "members bought "
                     "whole milk again in a later basket."]:
            self.assertTrue(said in text, said)
        # Each card links to its section further down.
        for anchor in ["most", "busy", "yoy", "size", "link", "repeat"]:
            self.assertTrue('href="#bi-' + anchor + '"' in text, anchor)
            self.assertTrue('id="bi-' + anchor + '"' in text, anchor)

    def test_the_key_findings_csv_is_in_the_header(self):
        app = self.open("Overview")
        labels = [item.label for item in app.get("download_button")]
        self.assertEqual(labels[0], "Key findings CSV")
        # No Key findings table any more.
        self.assertEqual(len(app.dataframe), 0)

    def test_the_side_panels_start_with_the_whole_picture(self):
        app = self.open("Overview")
        text = self.html(app)
        self.assertTrue("Top 10 most purchased items" in text)
        self.assertTrue("Only 6% of the 167 items, yet they reach two in "
                        "every three baskets." in text)
        self.assertTrue("The widest gap was <b>October</b>: 697 down to "
                        "569." in text)
        self.assertTrue("9,788" in text)
        self.assertTrue("Monthly average" in text)
        self.assertTrue("May 2014 · 711" in text)
        self.assertTrue("Average basket" in text)
        self.assertTrue("Repeat buyers" in text)
        self.assertTrue("1,789" in text)
        self.assertTrue("Based on only 5 baskets" in text)
        # The lift sum adds up: 4.7% / 0.32% = 14.7, not 4.7% / 0.3%.
        self.assertTrue("Lift: 4.7% ÷ 0.32%." in text)
        # Each repeated item's bar ends with its return rate, so the
        # lowest rate is not mistaken for the shortest bar.
        self.assertTrue("· 25.7%" in text)
        self.assertTrue("· 14.0%" in text)

    def test_a_chosen_bar_is_described(self):
        app = self.open("Overview")
        app.session_state["overview_chosen"] = {
            "most": "whole milk", "busy": "2014-05", "size": "2",
            "repeat": "whole milk"}
        app.run()
        self.no_errors(app)
        text = self.html(app)
        # Most purchased: rank, buyers and the gap to the next item.
        self.assertTrue("1 of 167" in text)
        self.assertTrue("1,786 (46%)" in text)
        self.assertTrue("536 more than other vegetables, the next item."
                        in text)
        # The month: its gap to the average and to May 2015.
        self.assertTrue("88 above the monthly average of 623" in text)
        self.assertTrue("94 more than May 2015." in text)
        # The size and the item bought again.
        self.assertTrue("1 of 10 sizes" in text)
        self.assertTrue("Came back for it" in text)

    def click(self, app, chart, label):
        """Click a bar of one of the Overview's charts (its hidden
        button) and run the page."""
        [item for item in app.button
         if item.key is not None
         and item.key.startswith("overview_" + chart + "_bar_")
         and item.label == "Choose " + label][0].click()
        return app.run()

    def test_a_click_chooses_a_bar_and_a_second_click_goes_back(self):
        app = self.open("Overview")
        self.click(app, "most", "soda")
        self.no_errors(app)
        self.assertEqual(app.session_state["overview_chosen"]["most"], "soda")
        self.assertTrue("4 of 167" in self.html(app))
        self.click(app, "most", "soda")
        self.assertIsNone(app.session_state["overview_chosen"]["most"])
        self.assertTrue("Top 10 most purchased items" in self.html(app))

    def test_the_figures_are_kept_until_the_baskets_change(self):
        app = self.open("Overview")
        kept = app.session_state["overview_facts"]
        self.click(app, "busy", "2014-05")
        self.assertIs(app.session_state["overview_facts"][1], kept[1])
        # A change to the baskets gives new totals, so they are read again.
        self.repository().replace_all_baskets([
            {"member_number": 1000, "date": "2015-03-01", "item": "soda",
             "quantity": 1}])
        app.run()
        self.assertEqual(
            app.session_state["overview_facts"][1]["totals"]["baskets"], 1)

    def test_the_years_can_be_shown_as_totals(self):
        app = self.open("Overview")
        app.radio(key="overview_year_view").set_value("Totals").run()
        self.no_errors(app)
        self.assertTrue("2015 ran below 2014 in every month"
                        in self.html(app))

    def test_fewer_rows_forget_a_bar_no_longer_shown(self):
        app = self.open("Overview")
        app.session_state["overview_chosen"] = {"most": "citrus fruit"}
        app.number_input(key="overview_rows").set_value(1).run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("Most purchased item" in text)
        self.assertTrue("baskets hold it" in text)
        self.assertIsNone(app.session_state["overview_chosen"]["most"])

    def test_one_year_of_baskets_has_nothing_to_compare(self):
        app = self.open("Overview")
        self.repository().replace_all_baskets([
            {"member_number": 1000, "date": "2015-03-01", "item": item,
             "quantity": 1} for item in ["soda", "bread"]])
        app.run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("Needs two years of data." in text)
        # One basket: no trusted pair and nothing bought again.
        self.assertTrue("No pair is bought together often enough" in text)
        self.assertTrue("No member bought the same item twice." in text)

    def test_the_charts_are_drawn_with_their_labels(self):
        app = self.open("Overview")
        text = self.html(app)
        # The count after each bar, and sizes 6 and over together.
        self.assertTrue('<span class="l">whole milk</span>' in text)
        self.assertTrue("<b>2,363</b>" in text)
        self.assertTrue("<span>6+ items</span>" in text)
        self.assertTrue("<b>10,012 · 66.9%</b>" in text)
        # The apostrophe is written as HTML writes it.
        self.assertTrue("<span>Jan &#x27;14</span>" in text)
        # Clicking the 6+ column describes those sizes together.
        self.click(app, "size", "6+")
        self.no_errors(app)
        self.assertTrue("6 items or more" in self.html(app))
        self.assertTrue('<div class="bi-hb off">' not in self.html(app))

    def test_item_names_are_shown_as_written(self):
        app = self.open("Overview")
        self.repository().replace_all_baskets([
            {"member_number": 1000, "date": "2015-03-01", "item": "<b>",
             "quantity": 1}])
        app.run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("&lt;b&gt;" in text)
        self.assertFalse("<b> is in" in text)


class TestItemLinksFilters(PageTestCase):
    """Item links uses the filters shared with Records and Statistics."""

    def apply(self, app, member=None, year=None):
        """Apply a member and/or year filter on the page and return it."""
        if member is not None:
            self.widget(app.text_input, "filters_", "_member").input(member)
        if year is not None:
            self.widget(app.selectbox, "filters_", "_year").select(year)
        return self.button(app, "Apply").click().run()

    def test_a_year_filter_builds_the_graph_from_that_year(self):
        app = self.apply(self.open("Item links"), year="2015")
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Linking the items in <b>6,982</b> baskets:" in text)

    def test_one_member_is_too_few_baskets(self):
        app = self.apply(self.open("Item links"), member="1808")
        self.no_errors(app)
        said = [item.value for item in app.info]
        self.assertEqual(said, [
            "Too few baskets pass these filters for any trusted link: a "
            "pair must share at least 5 baskets."
        ])
        # The search box holds only member 1808's items.
        baskets = self.repository().find_baskets(Filter(member_number=1808))
        names = set()
        for basket in baskets:
            for line in basket["items"]:
                names.add(line["item"])
        # Each choice reads "name · n baskets".
        shown = set()
        for option in app.selectbox(key="links_search").options:
            shown.add(option.split(" · ")[0])
        self.assertEqual(shown, names)

    def test_clearing_the_filter_gives_every_basket_again(self):
        app = self.apply(self.open("Item links"), member="1808")
        chip = [item for item in app.button
                if item.key is not None and item.key.endswith("_chip_member")]
        app = chip[0].click().run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Linking the items in <b>14,963</b> baskets:"
                        in text)

    def test_a_filter_keeps_the_chosen_item_when_it_still_passes(self):
        app = self.open("Item links")
        app.selectbox(key="links_search").select("yogurt").run()
        app = self.apply(app, year="2015")
        self.no_errors(app)
        self.assertEqual([item.value for item in app.warning], [])
        self.assertEqual(app.session_state["links_shown"], "yogurt")
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Customers who bought yogurt also bought<" in text)

    def test_an_item_the_filter_leaves_out_goes_back_to_the_overview(self):
        # toilet cleaner is only in 2014 baskets.
        app = self.open("Item links")
        app.selectbox(key="links_search").select("toilet cleaner").run()
        app = self.apply(app, year="2015")
        self.no_errors(app)
        self.assertEqual([item.value for item in app.warning], [])
        self.assertIsNone(app.session_state["links_shown"])

    def test_the_filter_shared_with_the_other_pages_is_used(self):
        # Records, Statistics and Item links keep one filter in the
        # session; one set elsewhere is already there when this page
        # is drawn.
        app = self.open("Item links")
        app.session_state["filter"] = Filter(year=2014)
        app = app.run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Linking the items in <b>7,981</b> baskets:" in text)
        chips = []
        for item in app.button:
            if item.key is not None and "_chip_" in item.key:
                chips.append(shown(item.label))
        self.assertEqual(chips, ["Year: 2014"])


class TestLoadADifferentFile(PageTestCase):
    """Loading a different CSV file once from the Dataset page."""

    GOOD_FILE = (
        "Member_number,Date,itemDescription\n"
        "1000,01-03-2015,whole milk\n"
        "1000,01-03-2015,bread\n"
        "1000,01-03-2015,bread\n"
        "2000,02-03-2015,soda\n"
        "3000,99-03-2015,eggs\n"
    )

    def write_upload(self, text):
        """Put text where the Upload pop-up reads its file."""
        with open(os.path.join(self.folder.name, "upload.csv"), "w",
                  encoding="utf-8") as file:
            file.write(text)

    def log_text(self):
        """Return the test's activity log as one piece of text."""
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, encoding="utf-8") as file:
            return file.read()

    def test_the_section_is_on_the_dataset_page(self):
        app = self.open("Dataset")
        self.no_errors(app)
        self.assertEqual(len(app.get("file_uploader")), 0)
        app = self.button(app, "Load a different file").click().run()
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Choose a CSV file<" in text)
        self.assertEqual(len(app.get("file_uploader")), 1)
        app = self.button(app, "Cancel").click().run()
        self.assertEqual(len(app.get("file_uploader")), 0)

    def test_the_pop_up_says_what_the_file_holds(self):
        self.write_upload(self.GOOD_FILE)
        app = self.open("Upload pop-up")
        self.no_errors(app)
        said = " ".join(shown(item.value) for item in app.markdown)
        # 5 rows: the bad date is left out, the second bread merged.
        self.assertTrue("my-baskets.csv: 5 rows read, 1 left out, 1 "
                        "repeat merged, 3 basket lines kept." in said)
        self.button(app, "Load this file")
        # Nothing changes until Confirm.
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_confirm_replaces_the_baskets_with_the_file(self):
        self.write_upload(self.GOOD_FILE)
        app = self.button(self.open("Upload pop-up"),
                          "Load this file").click()
        app.run()
        baskets = self.repository().find_baskets(Filter())
        codes = []
        for basket in baskets:
            codes.append(basket["basket_code"])
        self.assertEqual(sorted(codes),
                         ["1000_2015-03-01", "2000_2015-03-02"])
        self.assertTrue("Dataset loaded | 3 basket lines from "
                        "my-baskets.csv (uploaded)" in self.log_text())

    def test_errors_name_the_users_file_not_a_temporary_copy(self):
        self.write_upload("")
        app = self.open("Upload pop-up")
        self.assertEqual([shown(item.value) for item in app.error],
                         ["Dataset file is empty: my-baskets.csv"])

    def test_the_same_file_again_changes_nothing(self):
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        app = self.open("Upload pop-up")
        said = " ".join(item.value for item in app.markdown)
        self.assertTrue("The database already matches this file." in said)

    def test_the_upload_note_when_the_dataset_file_is_missing(self):
        # With no report below, the note does not point to one.
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        app = self.open("Dataset")
        app.session_state["cleaning_report"] = None
        app = app.run()
        notes = [shown(item.value) for item in app.info
                 if "uploaded file" in item.value]
        self.assertEqual(len(notes), 1)
        self.assertFalse("The report below" in notes[0])

    def test_a_new_session_after_an_upload_says_so(self):
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        app = self.open("Dataset")
        self.no_errors(app)
        said = [shown(item.value) for item in app.info]
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith(
            "The baskets in the database came from an uploaded file, "
            "my-baskets.csv, loaded "))

    def test_item_links_on_a_tiny_database_does_not_blame_filters(self):
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        app = self.open("Item links")
        self.no_errors(app)
        self.assertEqual([item.value for item in app.info], [
            "Too few baskets are in the database for any trusted link: a "
            "pair must share at least 5 baskets."
        ])

    def test_opening_the_reset_warning_leaves_the_report_alone(self):
        # The report shown must keep describing what is loaded until a
        # reset is confirmed (before the fix, drawing the warning put
        # the dataset file's report in its place).
        app = self.open("Dataset")
        report = dict(app.session_state["cleaning_report"])
        report["file"] = "my-baskets.csv"
        app.session_state["cleaning_report"] = report
        app = self.button(app, "Reset to dataset file").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["cleaning_report"]["file"],
                         "my-baskets.csv")

    def test_an_upload_named_like_the_dataset_file_is_noted(self):
        # The pop-up names every upload my-baskets.csv, so the log line
        # is changed to the dataset file's own name, as if the upload
        # had carried it. The note must still appear in a new session.
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        log = os.path.join(self.folder.name, "activity.log")
        with open(log, encoding="utf-8") as file:
            text = file.read()
        with open(log, "w", encoding="utf-8") as file:
            file.write(text.replace("my-baskets.csv",
                                    "Supermarket_dataset_PAI.csv"))
        app = self.open("Dataset")
        said = [shown(item.value) for item in app.info]
        self.assertEqual(len(said), 1)
        self.assertTrue("Supermarket_dataset_PAI.csv" in said[0])

    def test_no_upload_note_without_an_upload(self):
        app = self.open("Dataset")
        self.assertEqual([item.value for item in app.info], [])

    def test_a_file_without_the_columns_is_refused(self):
        self.write_upload("Member,When,What\n1000,01-03-2015,milk\n")
        app = self.open("Upload pop-up")
        errors = [shown(item.value) for item in app.error]
        self.assertEqual(errors,
                         ["Dataset file has no column called Member_number"])
        labels = [item.label for item in app.button]
        self.assertFalse("Load this file" in labels)
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_file_with_no_usable_row_is_refused(self):
        self.write_upload("Member_number,Date,itemDescription\n"
                          "1000,99-99-2015,milk\n")
        app = self.open("Upload pop-up")
        errors = [shown(item.value) for item in app.error]
        self.assertEqual(errors,
                         ["No row of my-baskets.csv could be used (1 row "
                          "read)."])
        labels = [item.label for item in app.button]
        self.assertFalse("Load this file" in labels)
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_confirm_reset_resets_and_says_so_once(self):
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        app = self.open("Dataset")
        app = self.button(app, "Reset to dataset file").click().run()
        app = self.button(app, "Confirm reset").click().run()
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 14963)
        self.assertEqual([item.value for item in app.success], [
            "The database was reset to the dataset file and cleaned just "
            "now. Every row was used."])
        # Once only: the next visit has no green message.
        app = app.run()
        self.assertEqual([item.value for item in app.success], [])

    def test_details_open_on_names_when_no_row_is_left_out(self):
        app = self.open("Dataset")
        self.assertEqual(app.radio(key="dataset_details").value,
                         "Item names tidied")
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue('<code>&quot;UHT-milk&quot;</code>' in text)
        app.radio(key="dataset_details").set_value("Rows left out").run()
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("No rows were left out." in text)
        # The panel: what the switch shows,
        # in rows, with no big number.
        self.assertTrue("<span>Rows left out</span><b>0</b>" in text)

    def test_a_reset_afterwards_offers_the_dataset_file_back(self):
        # After the upload, the reset question offers every basket of
        # the dataset file back (pressing Confirm reset is tested in
        # test_confirm_reset_resets_and_says_so_once).
        self.write_upload(self.GOOD_FILE)
        self.button(self.open("Upload pop-up"),
                    "Load this file").click().run()
        self.assertEqual(self.repository().count_baskets(), 2)
        app = self.open("Dataset")
        app = self.button(app, "Reset to dataset file").click().run()
        self.no_errors(app)
        said = " ".join(item.value for item in app.markdown)
        self.assertTrue("are in the file but not in the database. They "
                        "will be added." in said)
        self.button(app, "Confirm reset")


class TestBasketLines(PageTestCase):
    """The Records page's Basket lines view: the cleaned records one
    line per item, only shown."""

    def lines_view(self, app):
        """Switch the Records page to Basket lines and return it."""
        return app.radio(key="records_view").set_value("Basket lines").run()

    def test_the_page_opens_on_baskets(self):
        app = self.open("Records")
        self.assertEqual(app.radio(key="records_view").value, "Baskets")

    def test_every_line_of_every_basket(self):
        app = self.lines_view(self.open("Records"))
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("<th>Basket</th><th>Member</th><th>Date</th>"
                        "<th>Item</th>" in text.replace(' class="n"', ""))
        self.assertEqual(len(self.line_rows(app)), 10)
        self.assertTrue('<b>38,765</b>' in text)
        # At most 100 at once; Next shows the next ones.
        [item for item in app.button
         if item.key == "lines_rows_all"][0].click().run()
        self.assertEqual(len(self.line_rows(app)), 100)
        self.assertTrue("Lines 1 to 100 of 38,006." in
                        [item.value for item in app.caption])
        self.button(app, "Next").click().run()
        self.assertTrue("Lines 101 to 200 of 38,006." in
                        [item.value for item in app.caption])
        captions = [item.value for item in app.caption]
        self.assertTrue("38,006 basket lines in 14,963 baskets." in captions)

    def test_the_lines_follow_the_filters(self):
        app = self.open("Records")
        self.widget(app.text_input, "filters_", "_member").input("1808")
        app = self.button(app, "Apply").click().run()
        baskets = self.repository().find_baskets(Filter(member_number=1808))
        lines = 0
        for basket in baskets:
            lines = lines + len(basket["items"])
        app = self.lines_view(app)
        self.no_errors(app)
        rows = self.line_rows(app)
        self.assertEqual(len(rows), min(lines, 10))
        self.assertEqual(set(row[1] for row in rows), {"1808"})
        captions = " ".join(item.value for item in app.caption)
        self.assertTrue("Every line of the " + str(len(baskets))
                        + " baskets that pass the filters" in captions)

    def test_lines_cannot_be_changed(self):
        app = self.lines_view(self.open("Records"))
        labels = [item.label for item in app.button]
        self.assertFalse("Update" in labels)
        self.assertFalse("Delete" in labels)
        self.assertTrue("Add basket" in labels)

    def test_switching_back_shows_the_baskets(self):
        app = self.lines_view(self.open("Records"))
        app = app.radio(key="records_view").set_value("Baskets").run()
        self.no_errors(app)
        self.assertEqual(len(self.basket_rows(app)), 10)
        [item for item in app.button
         if item.key == "records_rows_all"][0].click().run()
        self.assertEqual(len(self.basket_rows(app)), 100)


class TestRecordsActions(PageTestCase):
    """Adding, updating and deleting baskets through the Records page."""

    def test_a_heading_sorts_the_baskets(self):
        # Clicking a heading sorts the table, and a
        # second click turns the order round.
        app = self.open("Records")
        self.assertEqual(self.basket_rows(app)[0][2], "2015-12-30")
        self.button(app, "Sort by items").click().run()
        self.no_errors(app)
        sizes = [int(row[3]) for row in self.basket_rows(app)]
        self.assertEqual(sizes, sorted(sizes))
        self.assertTrue(">Smallest baskets first<" in " ".join(
            item.proto.body for item in app.get("html")))
        self.button(app, "Sort by items").click().run()
        self.assertEqual(self.basket_rows(app)[0][:4],
                         ["1780_2015-07-12", "1780", "2015-07-12", "10"])
        self.button(app, "Sort by member").click().run()
        self.assertEqual(self.basket_rows(app)[0][1], "1000")

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def test_a_clicked_row_is_green_and_the_cross_closes_it(self):
        app = self.select_first_basket(self.open("Records")).run()
        self.assertEqual(self.html(app).count('<div class="bi-rec on">'), 1)
        [item for item in app.button
         if item.key == "records_close"][0].click().run()
        self.assertEqual(self.html(app).count('<div class="bi-rec on">'), 0)
        self.assertTrue(">Baskets<" in self.html(app))

    def test_clicking_the_row_again_goes_back(self):
        app = self.select_first_basket(self.open("Records")).run()
        app = self.select_first_basket(app).run()
        self.assertEqual(self.html(app).count('<div class="bi-rec on">'), 0)

    def test_update_opens_the_form_in_the_side_panel(self):
        app = self.select_first_basket(self.open("Records")).run()
        app = self.button(app, "Update").click().run()
        self.no_errors(app)
        first = self.repository().find_baskets(Filter())[0]
        self.assertTrue(">Update basket<" in self.html(app))
        self.assertEqual(self.widget(app.text_input, "form_", "_member")
                         .value, str(first["member_number"]))
        app = self.button(app, "Cancel").click().run()
        self.assertFalse(">Update basket<" in self.html(app))

    def test_delete_asks_in_the_side_panel(self):
        app = self.select_first_basket(self.open("Records")).run()
        app = self.button(app, "Delete").click().run()
        self.assertTrue("It cannot be undone." in self.html(app))
        app = self.button(app, "Cancel").click().run()
        self.assertFalse("It cannot be undone." in self.html(app))
        self.assertEqual(self.repository().count_baskets(), 14963)
        app = self.button(app, "Delete").click().run()
        app = self.button(app, "Confirm delete").click().run()
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 14962)

    def test_selecting_a_basket_shows_it(self):
        app = self.select_first_basket(self.open("Records")).run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        first = self.repository().find_baskets(Filter())[0]
        self.assertTrue('<span class="bi-n">' + first["basket_code"]
                        + '</span>' in text)
        self.button(app, "Update")
        self.button(app, "Delete")

    def test_add_basket_opens_the_empty_form(self):
        app = self.button(self.open("Records"), "Add basket").click().run()
        self.no_errors(app)
        self.assertEqual(self.widget(app.text_input, "form_", "_member")
                         .value, "")
        self.button(app, "Save")

    def test_adding_a_basket(self):
        app = self.open("Add form")
        self.widget(app.text_input, "form_", "_member").input("1000")
        self.widget(app.date_input, "form_", "_date").set_value(
            date(2016, 1, 5))
        self.widget(app.selectbox, "form_", "_item_0").select("whole milk")
        app = self.button(app, "Save").click().run()
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 14964)
        found = self.repository().find_baskets(
            Filter(member_number=1000, date_from="2016-01-05",
                   date_to="2016-01-05")
        )
        self.assertEqual(found[0]["items"],
                         [{"item": "whole milk", "quantity": 1}])

    def test_a_refused_member_number_says_why(self):
        app = self.open("Add form")
        self.widget(app.text_input, "form_", "_member").input("12ab")
        self.widget(app.date_input, "form_", "_date").set_value(
            date(2016, 1, 5))
        self.widget(app.selectbox, "form_", "_item_0").select("whole milk")
        app = self.button(app, "Save").click().run()
        messages = " ".join(item.value for item in app.error)
        self.assertTrue("member number" in messages.lower())
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_database_that_cannot_be_read_is_said_in_the_form(self):
        app = self.open("Add form")
        con = sqlite3.connect(os.path.join(self.folder.name, "test.db"))
        con.execute('ALTER TABLE "items" RENAME COLUMN "name" TO "gone"')
        con.commit()
        con.close()
        app = app.run()
        self.assertEqual([item.value for item in app.exception], [])
        self.assertTrue(app.error[0].value.startswith(
            "The items could not be read"))

    def test_the_form_keeps_its_lines_after_a_read_error(self):
        app = self.open("Update form")
        item = self.widget(app.selectbox, "form_", "_item_0").value
        path = os.path.join(self.folder.name, "test.db")
        con = sqlite3.connect(path)
        con.execute('ALTER TABLE "items" RENAME COLUMN "name" TO "gone"')
        con.commit()
        app = app.run()
        self.assertTrue(app.error[0].value.startswith(
            "The items could not be read"))
        self.button(app, "Save")
        con.execute('ALTER TABLE "items" RENAME COLUMN "gone" TO "name"')
        con.commit()
        con.close()
        app = app.run()
        self.no_errors(app)
        self.assertEqual(
            self.widget(app.selectbox, "form_", "_item_0").value, item)

    def test_an_update_the_log_cannot_take_is_remembered(self):
        app = self.open("Update form")
        self.widget(app.number_input, "form_", "_quantity_0").set_value(3)
        path = os.path.join(self.folder.name, "activity.log")
        os.remove(path)
        os.mkdir(path)
        app = self.button(app, "Save").click().run()
        self.assertEqual([item.value for item in app.exception], [])
        self.assertTrue(app.session_state["log_problem"].startswith(
            "The activity log could not be written"))
        self.assertTrue("was updated" in app.session_state["notice"])

    def test_a_basket_change_the_log_cannot_take_is_remembered(self):
        app = self.open("Delete pop-up")
        path = os.path.join(self.folder.name, "activity.log")
        os.remove(path)
        os.mkdir(path)
        app = self.button(app, "Confirm delete").click().run()
        self.assertEqual(self.repository().count_baskets(), 14962)
        self.assertTrue(app.session_state["log_problem"].startswith(
            "The activity log could not be written"))

    def test_confirming_a_new_item_saves_the_basket(self):
        app = self.open("Add form")
        app.session_state["form_waiting"] = {
            "member_number": 1000, "date": "2016-01-05",
            "items": [("star fruit", 2)], "new_names": ["star fruit"],
        }
        app = app.run()
        app = self.button(app, "Confirm").click().run()
        self.assertEqual([item.value for item in app.exception], [])
        found = self.repository().find_baskets(
            Filter(member_number=1000, date_from="2016-01-05",
                   date_to="2016-01-05"))
        self.assertEqual(found[0]["items"],
                         [{"item": "star fruit", "quantity": 2}])

    def test_the_quantity_box_stops_at_ninety_nine(self):
        app = self.open("Add form")
        box = self.widget(app.number_input, "form_", "_quantity_0")
        self.assertEqual(box.proto.max, 99)

    def test_the_same_item_twice_must_keep_to_the_limit(self):
        app = self.open("Add form")
        self.widget(app.text_input, "form_", "_member").input("1000")
        self.widget(app.date_input, "form_", "_date").set_value(
            date(2016, 1, 5))
        self.widget(app.selectbox, "form_", "_item_0").select("whole milk")
        self.widget(app.number_input, "form_", "_quantity_0").set_value(60)
        # In the program "Add another item" redraws the pop-up; here the
        # second line is added where the form keeps its lines.
        lines = app.session_state["form_lines"]
        app.session_state["form_lines"] = lines + [1]
        app = app.run()
        self.widget(app.selectbox, "form_", "_item_1").select("whole milk")
        self.widget(app.number_input, "form_", "_quantity_1").set_value(60)
        app = self.button(app, "Save").click().run()
        said = [shown(item.value) for item in app.error]
        self.assertEqual(said, [
            "Quantity must be a whole number from 1 to 99, not 120 "
            "(whole milk)"])
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_date_the_field_refuses_is_not_called_empty(self):
        app = self.open("Add form")
        self.widget(app.text_input, "form_", "_member").input("1000")
        self.widget(app.selectbox, "form_", "_item_0").select("whole milk")
        app = self.button(app, "Save").click().run()
        said = [shown(item.value) for item in app.error]
        self.assertEqual(said,
                         ["Date must be chosen, from 2000-01-01 to today"])

    def test_updating_a_basket(self):
        app = self.open("Update form")
        member = self.widget(app.text_input, "form_", "_member").value
        self.widget(app.number_input, "form_", "_quantity_0").set_value(3)
        app = self.button(app, "Save").click().run()
        self.no_errors(app)
        changed = self.repository().find_baskets(
            Filter(member_number=int(member)))
        quantities = []
        for basket in changed:
            quantities.append(basket["items"][0]["quantity"])
        self.assertTrue(3 in quantities)

    def test_deleting_a_basket(self):
        app = self.open("Delete pop-up")
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("It cannot be undone." in text)
        app = self.button(app, "Confirm delete").click().run()
        self.no_errors(app)
        self.assertEqual(self.repository().count_baskets(), 14962)


class TestFormKeepsItsLines(PageTestCase):
    """The basket form keeps what is in its item lines when the item
    list cannot be read, when it can be read again, and after Go back
    from the new-item warning.

    AppTest only sends an item field's value back to the program when
    the value is one of the field's choices. The browser sends whatever
    the field holds, which matters here: a newly typed item, or a
    choice list that has changed. So for these tests AppTest's item
    field is made to answer as the browser does.
    """

    def setUp(self):
        super().setUp()
        self.usual_state = Selectbox._widget_state

        def browser_state(field):
            state = WidgetState()
            state.id = field.id
            value = field.root.session_state[field.key]
            if value is not None:
                state.string_value = value
            return state

        Selectbox._widget_state = property(browser_state)

    def tearDown(self):
        Selectbox._widget_state = self.usual_state
        super().tearDown()

    def break_the_items_table(self):
        """Make the item list unreadable; return the connection that
        mends it."""
        con = sqlite3.connect(os.path.join(self.folder.name, "test.db"))
        con.execute('ALTER TABLE "items" RENAME COLUMN "name" TO "gone"')
        con.commit()
        return con

    def mend_the_items_table(self, con):
        con.execute('ALTER TABLE "items" RENAME COLUMN "gone" TO "name"')
        con.commit()
        con.close()

    def first_item(self, app):
        """Return what the first item line holds."""
        key = self.widget(app.selectbox, "form_", "_item_0").key
        return app.session_state[key]

    def test_an_update_form_with_no_saved_choices_keeps_its_lines(self):
        # The choices go from none (the read fails and no list was
        # saved) to the full list; the line must survive both changes.
        app = self.open("Update form")
        item = self.first_item(app)
        self.assertTrue(item is not None)
        app.session_state["form_item_names"] = []
        con = self.break_the_items_table()
        app = app.run()
        self.assertEqual(self.first_item(app), item)
        self.mend_the_items_table(con)
        app = app.run()
        self.assertEqual([each.value for each in app.exception], [])
        self.assertEqual(self.first_item(app), item)
        app = app.run()
        self.assertEqual(self.first_item(app), item)

    def test_go_back_from_the_new_item_warning_keeps_the_form(self):
        app = self.open("Add form")
        self.widget(app.text_input, "form_", "_member").input("1000")
        self.widget(app.date_input, "form_", "_date").set_value(
            date(2016, 1, 5))
        key = self.widget(app.selectbox, "form_", "_item_0").key
        app.session_state[key] = "star fruit"
        self.widget(app.number_input, "form_", "_quantity_0").set_value(2)
        # The Save press is sent on its own, as AppTest cannot send
        # back an item that is not one of the field's choices.
        app.session_state["form_waiting"] = {
            "member_number": 1000, "date": "2016-01-05",
            "items": [("star fruit", 2)], "new_names": ["star fruit"],
        }
        app = app.run()
        self.assertEqual([item.value for item in app.warning],
                         ['This adds a new item: "star fruit"'])
        # In the program the pop-up then redraws itself. Here the form
        # is not inside a pop-up, so that redraw is refused and the
        # form is drawn again by hand.
        app = self.button(app, "Go back").click().run()
        app = app.run()
        self.assertEqual([item.value for item in app.exception], [])
        self.assertEqual(
            self.widget(app.text_input, "form_", "_member").value, "1000")
        chosen = self.widget(app.date_input, "form_", "_date").value
        self.assertEqual(chosen.strftime("%Y-%m-%d"), "2016-01-05")
        item_key = self.widget(app.selectbox, "form_", "_item_0").key
        self.assertEqual(app.session_state[item_key], "star fruit")
        self.assertEqual(
            self.widget(app.number_input, "form_", "_quantity_0").value, 2)
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_newly_typed_item_survives_a_read_error(self):
        # AppTest cannot type, so the name is put where the field
        # keeps it; from then on it is sent back as the browser would.
        app = self.open("Add form")
        key = self.widget(app.selectbox, "form_", "_item_0").key
        app.session_state[key] = "zzz new"
        app = app.run()
        self.assertEqual(self.first_item(app), "zzz new")
        con = self.break_the_items_table()
        app = app.run()
        self.assertEqual(self.first_item(app), "zzz new")
        self.mend_the_items_table(con)
        app = app.run()
        self.assertEqual(self.first_item(app), "zzz new")
        app = app.run()
        self.assertEqual(self.first_item(app), "zzz new")


class TestOtherPageActions(PageTestCase):
    """The main action on each of the other pages."""


    def use_example(self, name, run=False):
        """Pick a ready-made query in the Find a query pop-up and press
        Use this query (or Use and run); return the SQL page."""
        app = self.open("Find a query pop-up")
        app.radio(key="sql_pick").set_value(name).run()
        label = "Use and run ▶" if run else "Use this query"
        return self.button(app, label).click().run()

    def has_result(self, app):
        """Return True if a result panel is shown."""
        return any("bi-box-sql-result" in str(item.key) for item in
                   app.get("flex_container")) or any(
            ">Rows returned<" in item.proto.body for item in app.get("html"))
    def test_a_filter_narrows_the_statistics(self):
        app = self.open("Statistics")
        self.widget(app.text_input, "filters_", "_member").input("1808")
        app = self.button(app, "Apply").click().run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("from 1 member" in text)
        self.assertFalse("from 3,898 members" in text)

    def html(self, app):
        """Return everything the page drew with st.html, as one text."""
        return " ".join(item.proto.body for item in app.get("html"))

    def test_the_years_of_one_member_are_compared(self):
        # Member 3737 has 6 baskets in 2014 and 5 in 2015.
        app = self.open("Statistics")
        app.session_state["filter"] = Filter(member_number=3737)
        app = app.run()
        self.no_errors(app)
        app.radio(key="activity_view").set_value("Compare years").run()
        text = self.html(app)
        self.assertTrue("-16.7%" in text)
        self.assertTrue("5 baskets" in text)

    def test_the_filtered_item_is_left_out_of_the_lists(self):
        # The one basket with kitchen utensil holds 3 other items.
        app = self.open("Statistics")
        app.session_state["filter"] = Filter(item="kitchen utensil")
        app = app.run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("of 3 items" in text)
        items = [line[0] for line in
                 TestStatisticsSections.first_table_rows(self, app)]
        self.assertEqual(len(items), 3)
        self.assertFalse("kitchen utensil" in items)

    def test_a_month_filter_shows_only_that_month(self):
        app = self.open("Statistics")
        app.session_state["filter"] = Filter(month=7)
        app = app.run()
        self.no_errors(app)
        text = self.html(app)
        self.assertTrue("Jul 2014 · 680" in text)
        self.assertTrue("Jul 2015 · 578" in text)

    def test_a_query_with_no_rows_keeps_its_headings(self):
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input(
            "SELECT name, id FROM items WHERE 1 = 0").run()
        app = self.button(app, "Run query").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["sql_result"]["columns"],
                         ["name", "id"])
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("<th>name</th><th>id</th>" in text)
        self.assertTrue("0 rows" in [item.value for item in app.caption])

    def test_a_huge_query_is_cut_and_says_so(self):
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input(
            "SELECT * FROM transactions, items").run()
        app = self.button(app, "Run query").click().run()
        self.no_errors(app)
        self.assertEqual(len(app.session_state["sql_result"]["rows"]), 10000)
        captions = " ".join(item.value for item in app.caption)
        self.assertTrue("The first 10,000 rows; the query gives more."
                        in captions)

    def test_no_old_result_under_a_changed_query(self):
        app = self.use_example("Most active members")
        app = self.button(app, "Run query").click().run()
        self.assertTrue(self.has_result(app))
        app.text_area(key="sql_text").input("SELECT 1").run()
        self.assertFalse(self.has_result(app))

    def test_typed_text_in_an_error_is_shown_as_written(self):
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input("**DROP** TABLE items").run()
        app = self.button(app, "Run query").click().run()
        self.assertTrue(app.error[0].value.startswith(
            "Only SELECT queries can be run here; this one starts with "
            "\\*\\*DROP\\*\\*"))

    def test_a_name_copied_from_the_page_still_matches(self):
        # The page shows "artif. sweetener" with a word joiner before the
        # full stop; a copied name carries it.
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input(
            "SELECT COUNT(*) AS n FROM items "
            "WHERE name = 'artif\u2060. sweetener'").run()
        app = self.button(app, "Run query").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["sql_result"]["rows"], [(1,)])

    def test_a_log_that_cannot_be_written_is_not_a_dataset_problem(self):
        app = self.open("SQL queries")
        path = os.path.join(self.folder.name, "activity.log")
        os.remove(path)
        os.mkdir(path)
        app.text_area(key="sql_text").input("SELECT 1").run()
        app = self.button(app, "Run query").click().run()
        self.assertEqual(app.session_state["problem"], None)
        self.assertTrue(app.session_state["log_problem"].startswith(
            "The activity log could not be written"))

    def test_the_log_warning_stays_after_a_later_line_is_written(self):
        # The first line is still missing, so the warning is kept.
        app = self.open("SQL queries")
        path = os.path.join(self.folder.name, "activity.log")
        os.remove(path)
        os.mkdir(path)
        app.text_area(key="sql_text").input("SELECT 1").run()
        app = self.button(app, "Run query").click().run()
        os.rmdir(path)
        app.text_area(key="sql_text").input("SELECT 2").run()
        app = self.button(app, "Run query").click().run()
        self.assertTrue(app.session_state["log_problem"].startswith(
            "The activity log could not be written"))

    def test_the_overview_and_activity_log_say_the_log_failed(self):
        message = "The activity log could not be written: x.log"
        for title, ending in [
                ("Overview", " The Activity log page has the details."),
                ("Activity log", " Something done or tried in this "
                                 "visit has no line in the log below.")]:
            app = self.open(title)
            app.session_state["log_problem"] = message
            app = app.run()
            said = [shown(item.value) for item in app.warning]
            self.assertTrue(message + "." + ending in said, title)

    def test_no_old_result_under_an_empty_box(self):
        app = self.use_example("Most active members")
        app = self.button(app, "Run query").click().run()
        app.text_area(key="sql_text").input("").run()
        self.assertFalse(self.has_result(app))

    def test_an_example_query_gives_rows(self):
        app = self.use_example("Most active members", run=True)
        self.no_errors(app)
        self.assertEqual(len(app.session_state["sql_result"]["rows"]), 10)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Most active members<" in text)
        # Member numbers without commas, as stored.
        self.assertTrue('<td class="n">3737</td>' in text)

    def test_two_columns_with_one_name_are_both_shown(self):
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input(
            "SELECT 1 AS id, 2 AS id, 3 AS name").run()
        app = self.button(app, "Run query").click().run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue('<th class="n">id</th><th class="n">id (2)</th>'
                        '<th class="n">name</th>' in text)
        self.assertTrue('<td class="n">1</td><td class="n">2</td>'
                        '<td class="n">3</td>' in text)

    def test_a_change_is_refused_on_the_sql_page(self):
        app = self.open("SQL queries")
        app.text_area(key="sql_text").input("DELETE FROM members").run()
        app = self.button(app, "Run query").click().run()
        self.assertTrue(len(app.error) >= 1)
        self.assertEqual(self.queries().count_members(Filter()), 3898)

    def test_choosing_an_item_on_item_links(self):
        app = self.open("Item links")
        app.selectbox(key="links_search").select("frankfurter").run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue(">Customers who bought frankfurter also bought<"
                        in text)
        self.assertTrue(">Linked to frankfurter, up to 2 steps<" in text)
        # All items goes back to the overview.
        self.button(app, "All items").click().run()
        self.assertIsNone(app.session_state["links_shown"])

    def test_a_chosen_hub_and_pair_open_their_items(self):
        app = self.open("Item links")
        self.links_button(app, "links_connected_bar_",
                          "Choose sausage").click()
        app.run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("lift 2.59" in text)
        self.button(app, "See links for sausage").click().run()
        self.assertEqual(app.session_state["links_shown"], "sausage")

    def test_a_related_item_can_be_moved_to(self):
        app = self.open("Item links")
        app.selectbox(key="links_search").select("whole milk").run()
        self.links_button(app, "links_related_go_",
                          "Move to brandy").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["links_shown"], "brandy")

    def test_a_click_on_also_bought_moves_to_that_item(self):
        app = self.open("Item links")
        app.selectbox(key="links_search").select("whole milk").run()
        self.links_button(app, "links_also_go_",
                          "Move to softener").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["links_shown"], "softener")

    def links_button(self, app, start, label):
        """Return the Item links button whose key starts with start and
        whose label is label (the buttons that cannot be seen over a bar,
        a row or a ring's dot)."""
        return [item for item in app.button
                if item.key is not None and item.key.startswith(start)
                and item.label == label][0]

    def test_item_links_draws_its_chips_panel_and_rings(self):
        # Lift chips, the side panel's wording, the
        # rings' dots move to their item.
        app = self.open("Item links")
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("<b>sausage, 9</b>" in text)
        self.assertTrue("Strong links in all" in text)
        self.assertTrue('<span class="bi-lift lo">0.77</span>' in text)
        # Every lift has two decimals: rolls/buns + whole milk is 0.80,
        # not 0.8 beside 0.77.
        self.assertTrue('<span class="bi-lift lo">0.80</span>' in text)
        self.assertFalse('<span class="bi-lift lo">0.8</span>' in text)
        app.selectbox(key="links_search").select("whole milk").run()
        self.links_button(app, "links_ring_",
                          "Move to brandy").click().run()
        self.no_errors(app)
        self.assertEqual(app.session_state["links_shown"], "brandy")

    def test_an_item_ending_in_s_has_a_plain_possessive(self):
        # "other vegetables' baskets", not "other vegetables's".
        app = self.open("Item links")
        app.selectbox(key="links_search").select("other vegetables").run()
        self.no_errors(app)
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("the share of other vegetables' baskets" in text)
        self.assertFalse("vegetables's" in text)
        app.selectbox(key="links_search").select("sausage").run()
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("the share of sausage's baskets" in text)

    def test_the_reset_warning_appears(self):
        app = self.open("Dataset")
        app = self.button(app, "Reset to dataset file").click().run()
        self.no_errors(app)
        said = [item.value for item in app.markdown]
        self.assertTrue("This loads the dataset file again and undoes any "
                        "baskets added, changed or deleted since." in said)
        self.button(app, "Confirm reset")
        # Nothing is replaced until the reset is confirmed.
        self.assertEqual(self.repository().count_baskets(), 14963)

    def test_a_change_appears_in_the_activity_log(self):
        app = self.open("Delete pop-up")
        self.button(app, "Confirm delete").click().run()
        app = self.open("Activity log")
        self.no_errors(app)
        self.assertEqual(self.log_counts(app)["Changes to baskets"], "1")


class TestNothingUsable(PageTestCase):
    """A first start where no row of the file can be used says so; it
    does not open on an empty program without a word.
    The wrong setting here is the date format: the file's dates
    are day first, and this format expects the year first."""

    WRONG_FORMAT = "%Y/%m/%d"
    SAID = ("No row of Supermarket_dataset_PAI.csv could be used "
            "(38,765 rows read), so no baskets were loaded. If every "
            "date was refused, check date_format in settings.ini.")

    def log_text(self):
        """Return the test's activity log as one piece of text."""
        path = os.path.join(self.folder.name, "activity.log")
        with open(path, encoding="utf-8") as file:
            return file.read()

    def test_the_overview_gives_the_warning(self):
        app = self.open("Overview", self.WRONG_FORMAT)
        self.assertEqual([item.value for item in app.exception], [])
        warnings = [shown(item.value) for item in app.warning]
        self.assertEqual(
            warnings, [self.SAID + " The Dataset page has the details."]
        )
        self.assertEqual(self.repository().count_baskets(), 0)

    def test_it_is_logged_as_a_failed_load_not_a_load(self):
        self.open("Overview", self.WRONG_FORMAT)
        log = self.log_text()
        self.assertTrue("Dataset load failed" in log)
        self.assertTrue("No row of Supermarket_dataset_PAI.csv" in log)
        self.assertFalse("Dataset loaded" in log)

    def test_the_dataset_page_shows_every_row_left_out(self):
        app = self.open("Dataset", self.WRONG_FORMAT)
        self.assertEqual([item.value for item in app.exception], [])
        self.assertEqual([shown(item.value) for item in app.error],
                         [self.SAID])
        tiles = self.steps(app)
        self.assertEqual(tiles["Rows in the file"], "38,765")
        self.assertEqual(tiles["Rows left out"], "38,765")
        self.assertEqual(tiles["Basket lines kept"], "0")

    def test_the_right_format_still_loads_everything(self):
        app = self.open("Overview")
        self.no_errors(app)
        self.assertEqual([item.value for item in app.warning], [])
        self.assertTrue("Dataset loaded" in self.log_text())
        self.assertEqual(self.repository().count_baskets(), 14963)


class TestFilterChips(PageTestCase):
    """The Filters button and the chips under the title."""

    def filtered_statistics(self):
        """Open Statistics with member 1808 and the year 2015 applied."""
        app = self.open("Statistics")
        self.widget(app.text_input, "filters_", "_member").input("1808")
        self.widget(app.selectbox, "filters_", "_year").select("2015")
        return self.button(app, "Apply").click().run()

    def filters_label(self, app):
        """Return the Filters button's label. AppTest holds a drop-down
        as a block, with its label in the block's description."""
        return app.get("popover")[0].proto.popover.label

    def chip_labels(self, app):
        """Return the labels of the chips (and Clear all) on the page."""
        labels = []
        for item in app.button:
            if item.key is not None and "_chip_" in item.key:
                labels.append(shown(item.label))
        return labels

    def test_no_chips_before_filtering(self):
        app = self.open("Statistics")
        self.assertEqual(self.chip_labels(app), [])
        self.assertEqual(self.filters_label(app), "Filters")

    def test_the_button_counts_and_a_chip_shows_each_filter(self):
        app = self.filtered_statistics()
        self.no_errors(app)
        self.assertEqual(self.filters_label(app), "Filters (2)")
        self.assertEqual(self.chip_labels(app),
                         ["Member 1808", "Year: 2015", "Clear all"])
        # The chips are the one place the filters are named.
        self.assertEqual(app.get("badge"), [])

    def test_a_chip_takes_away_just_its_filter(self):
        app = self.filtered_statistics()
        app = self.button(app, "Member 1808").click().run()
        self.no_errors(app)
        self.assertEqual(self.chip_labels(app), ["Year: 2015"])
        self.assertEqual(self.filters_label(app), "Filters (1)")

    def test_clear_all_takes_every_filter_away(self):
        app = self.filtered_statistics()
        app = self.button(app, "Clear all").click().run()
        self.assertEqual(self.chip_labels(app), [])
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Counting 14,963 baskets from 3,898 members"
                        in text)

    def test_a_refused_choice_is_shown_under_the_title(self):
        app = self.open("Records")
        self.widget(app.text_input, "filters_", "_member").input("12ab")
        app = self.button(app, "Apply").click().run()
        messages = " ".join(item.value for item in app.error)
        self.assertTrue("member number" in messages.lower())
        self.assertEqual(self.chip_labels(app), [])

    def test_the_search_filters_by_an_item(self):
        app = self.open("Records")
        self.assertEqual(app.selectbox(key="records_search").options[0]
                         .rstrip(), "whole milk · 2,363 baskets")
        app.selectbox(key="records_search").select("whole milk").run()
        self.no_errors(app)
        self.assertEqual(self.chip_labels(app), ["Item: whole milk"])
        text = " ".join(item.proto.body for item in app.get("html"))
        self.assertTrue("Showing only the <b>2,363</b> baskets that contain "
                        "whole milk, from <b>1,786</b> members." in text)

    def test_the_search_takes_a_member_number(self):
        app = self.open("Records search")
        app.session_state["test_typed"] = "1808"
        app = app.run()
        self.no_errors(app)
        self.assertEqual(self.chip_labels(app), ["Member 1808"])
        app.session_state["test_typed"] = "12"
        app = app.run()
        self.assertTrue("Member numbers have 4 digits, 1000 to 9999"
                        in app.error[0].value)
        app.session_state["test_typed"] = "Whole Milk"
        app = app.run()
        self.assertEqual(self.chip_labels(app),
                         ["Member 1808", "Item: whole milk", "Clear all"])

    def test_the_records_page_shares_the_filters(self):
        app = self.open("Records")
        self.widget(app.text_input, "filters_", "_member").input("1808")
        app = self.button(app, "Apply").click().run()
        self.no_errors(app)
        self.assertEqual(self.chip_labels(app), ["Member 1808"])


class TestPolish(PageTestCase):
    """The four fixes from the polish pass."""


    def test_the_load_line_counts_basket_lines(self):
        self.open("Activity log")
        with open(os.path.join(self.folder.name, "activity.log")) as file:
            text = file.read()
        self.assertTrue("38,006 basket lines from" in text)

    def test_the_list_length_boxes_say_rows_to_show(self):
        for title in ["Statistics", "Item links"]:
            app = self.open(title)
            labels = [item.label for item in app.number_input]
            self.assertTrue("Rows to show" in labels, title)
            self.assertFalse("Rows" in labels, title)


class TestSearchLabels(unittest.TestCase):
    """The search lists' labels are padded so that, among equally close
    matches, the most bought comes first."""

    def test_labels_put_the_most_bought_first(self):
        part = ScreenPart(None, None)
        labels = part._search_labels(
            {"whole milk": 2363, "uht-milk": 320, "oil": 1})
        # The more bought, the shorter: a little higher in Streamlit's
        # order among equally close matches, never by 0.1 or more.
        lengths = [len(label) for label in labels.values()]
        self.assertEqual(lengths, sorted(lengths))
        self.assertTrue(lengths[-1] - lengths[0] <= 19)
        self.assertEqual(labels["whole milk"].rstrip(),
                         "whole milk · 2,363 baskets")
        self.assertEqual(labels["oil"].rstrip(), "oil · 1 basket")
        # The most bought stays first.
        self.assertEqual(list(labels)[0], "whole milk")


class TestPlain(unittest.TestCase):
    """ScreenPart._plain stops Markdown, emoji codes and links."""

    def setUp(self):
        self.part = ScreenPart(None, None)

    def test_an_email_address_and_a_www_name_are_broken_up(self):
        self.assertEqual(self.part._plain("orders@shop.com"),
                         "orders@\u200bshop\u2060\\.com")
        self.assertEqual(self.part._plain("www.a.b"),
                         "www\u2060\\.a\u2060\\.b")

    def test_a_full_stop_is_never_left_alone_on_a_line(self):
        # A zero-width space before a full stop lets the line break
        # there; the word joiner does not.
        text = self.part._plain("Baskets are changed on the Records page.")
        self.assertFalse("\u200b\\." in text)
        self.assertTrue(text.endswith("page\u2060\\."))

    def test_it_reads_as_written(self):
        for text in ["a*b*", "size:large", "2015. baskets.csv",
                     "orders@shop.com.csv", "$x$ tea"]:
            self.assertEqual(shown(self.part._plain(text)), text)


class TestSentence(unittest.TestCase):
    """ScreenPart._sentence ends a message with one full stop."""

    def setUp(self):
        self.part = ScreenPart(None, None)

    def test_a_full_stop_is_added(self):
        self.assertEqual(self.part._sentence("File not found: a.csv"),
                         "File not found: a.csv.")

    def test_a_message_with_one_keeps_it(self):
        self.assertEqual(self.part._sentence("No rows."), "No rows.")


def start_up_error_script():
    """Show the start-up error, as main.py does when the system cannot
    start."""
    from basket_system.user_interface import UserInterface

    UserInterface.show_start_up_error(
        "The database could not be opened: /Users/a_b/x@y.com/*db*")


class TestStartUpError(unittest.TestCase):
    """The start-up error is shown as written."""

    def test_it_is_shown_as_written(self):
        app = AppTest.from_function(start_up_error_script,
                                    default_timeout=60).run()
        self.assertEqual(
            shown(app.error[0].value),
            "The database could not be opened: /Users/a_b/x@y.com/*db*")
        self.assertTrue("\\*db\\*" in app.error[0].value)


class TestColumnNames(unittest.TestCase):
    """The SQL queries page gives every column of a result its own
    name, so none is lost."""

    def setUp(self):
        from basket_system.pages.sql_page import SqlPage
        self.page = SqlPage(None, None, None, None)

    def test_different_names_are_left_alone(self):
        self.assertEqual(self.page._column_names(["id", "name"]),
                         ["id", "name"])

    def test_a_repeated_name_is_numbered(self):
        self.assertEqual(
            self.page._column_names(["id", "name", "id", "id", "name"]),
            ["id", "name", "id (2)", "id (3)", "name (2)"],
        )

    def test_a_numbered_name_never_matches_a_real_column(self):
        self.assertEqual(
            self.page._column_names(["id", "id (2)", "id"]),
            ["id", "id (2)", "id (3)"],
        )
        self.assertEqual(
            self.page._column_names(["id", "id", "id (2)"]),
            ["id", "id (3)", "id (2)"],
        )

    def test_no_columns(self):
        self.assertEqual(self.page._column_names([]), [])


class TestTableHeight(unittest.TestCase):
    """A table is only as tall as its lines, up to TABLE_HEIGHT, so a
    short one leaves no empty box (polish fix 1). AppTest does not show
    a table's height, so the helper is checked on its own."""

    def setUp(self):
        self.part = ScreenPart(None, None)

    def test_one_line_and_the_heading(self):
        self.assertEqual(self.part._table_height(1), 73)

    def test_each_line_adds_35_pixels(self):
        self.assertEqual(self.part._table_height(3) -
                         self.part._table_height(2), 35)

    def test_a_long_table_stops_at_the_most(self):
        self.assertEqual(self.part._table_height(14963),
                         ScreenPart.TABLE_HEIGHT)
        # 14 lines and the heading are 528 pixels; 15 would pass 560.
        self.assertEqual(self.part._table_height(14), 528)
        self.assertEqual(self.part._table_height(15), ScreenPart.TABLE_HEIGHT)

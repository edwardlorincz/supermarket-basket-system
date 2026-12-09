"""Tests for ReportExporter and its two formats, CsvFormat and ExcelFormat.

Run from the Project folder with:  python -m unittest

The files are read back to check them: a CSV file as text, an Excel
file with pandas. The report's figures use the small set of baskets
described in test_basket_repository (SUMMARY_RECORDS):
    8 baskets; bread in 5, butter 2, eggs 3, soda 3, whole milk 3.
    Bought together: bread + soda 3 baskets, bread + whole milk 2, and
    five other pairs once each.
"""

import os
import tempfile
import unittest
from io import BytesIO

import pandas as pd

from basket_system.algorithm_service import AlgorithmService
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import BasketRepository
from basket_system.database_manager import DatabaseManager
from basket_system.input_validator import InputValidator
from basket_system.report_exporter import (
    CsvFormat,
    ExcelFormat,
    ExportFormat,
    ReportExporter,
    ReportExporterError,
)
from basket_system.statistics_queries import StatisticsQueries
from tests.test_algorithm_service import LinkSettings
from tests.test_basket_repository import SUMMARY_RECORDS


TABLE = [
    {"Item": "whole milk", "Baskets": 2363},
    {"Item": "fruit/vegetable juice, other", "Baskets": 711},
]


class TestFormats(unittest.TestCase):

    def test_csv_holds_the_table_with_a_header(self):
        content = CsvFormat().file_content({"Most purchased": TABLE})
        lines = content.decode("utf-8-sig").splitlines()
        self.assertEqual(lines[0], "Item,Baskets")
        self.assertEqual(lines[1], "whole milk,2363")

    def test_csv_quotes_a_comma_inside_a_value(self):
        content = CsvFormat().file_content({"Most purchased": TABLE})
        lines = content.decode("utf-8-sig").splitlines()
        self.assertEqual(lines[2], '"fruit/vegetable juice, other",711')

    def test_csv_holds_exactly_one_table(self):
        for sections in [{}, {"A": TABLE, "B": TABLE}]:
            with self.assertRaises(ReportExporterError):
                CsvFormat().file_content(sections)

    def test_excel_has_a_sheet_per_section(self):
        content = ExcelFormat().file_content({"Items": TABLE,
                                              "Members": TABLE[:1]})
        sheets = pd.read_excel(BytesIO(content), sheet_name=None)
        self.assertEqual(list(sheets), ["Items", "Members"])
        self.assertEqual(list(sheets["Items"]["Item"]),
                         ["whole milk", "fruit/vegetable juice, other"])
        self.assertEqual(len(sheets["Members"]), 1)

    def test_each_format_names_its_file_and_type(self):
        self.assertEqual(CsvFormat.extension, "csv")
        self.assertEqual(CsvFormat.mime_type, "text/csv")
        self.assertEqual(ExcelFormat.extension, "xlsx")

    def test_the_base_format_cannot_be_used_on_its_own(self):
        with self.assertRaises(TypeError):
            ExportFormat()


class ReportTestCase(unittest.TestCase):
    """Gives each test a throwaway database with the summary baskets."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(
            os.path.join(self.folder.name, "test.db")
        )
        repository = BasketRepository(manager)
        repository.replace_all_baskets(SUMMARY_RECORDS)
        validator = InputValidator()
        queries = StatisticsQueries(manager)
        self.exporter = ReportExporter(
            BasketAnalytics(queries, validator),
            AlgorithmService(repository, queries, validator,
                             LinkSettings()),
            repository,
        )
        self.repository = repository

    def tearDown(self):
        DatabaseManager.forget_instance()
        self.folder.cleanup()


class TestExport(ReportTestCase):

    def test_export_uses_the_format_it_is_given(self):
        # The Strategy pattern: the same call, two kinds of file.
        csv = self.exporter.export({"Items": TABLE}, CsvFormat())
        excel = self.exporter.export({"Items": TABLE}, ExcelFormat())
        self.assertTrue(csv.decode("utf-8-sig").startswith("Item,"))
        self.assertEqual(
            list(pd.read_excel(BytesIO(excel), sheet_name=None)), ["Items"]
        )


class TestKeyFindings(ReportTestCase):
    """The six findings the Overview shows as cards (build log entry
    251). The summary baskets by month: Dec 2014 1, Jan 2015 2, Feb 2015
    2, Mar 2015 3. By size: 1 item 2 baskets, 2 items 4, 3 items 2.
    Bought again: bread by members 1000 and 2000; whole milk by 1000;
    soda by 2000."""

    def findings(self):
        """Return the key findings as {Finding: (Result, Where)}."""
        found = {}
        for row in self.exporter.key_findings():
            found[row["Finding"]] = (row["Result"], row["Where to look"])
        return found

    def test_key_findings_from_the_whole_dataset(self):
        findings = self.findings()
        self.assertEqual(findings["Most purchased item"],
                         ("bread, in 62.5% of baskets", "Statistics"))
        self.assertEqual(findings["Busiest month"],
                         ("March 2015, 3 baskets", "Statistics"))
        # 2014 has 1 basket and 2015 has 7.
        self.assertEqual(findings["2015 against 2014"],
                         ("600.0% more baskets", "Statistics"))
        self.assertEqual(findings["Usual basket"],
                         ("2 items, in 50.0% of baskets", "Statistics"))
        # Trusted pairs (at least 2 baskets): bread + soda lift
        # (3/5)/(3/8) = 1.6; bread + whole milk (2/5)/(3/8) = 1.07.
        self.assertEqual(findings["Strongest link"],
                         ("bread with soda, lift 1.6", "Item links"))
        self.assertEqual(findings["Most repeated item"],
                         ("bread, bought again by 2 members",
                          "Statistics"))

    def test_the_findings_come_in_the_order_of_the_cards(self):
        names = [row["Finding"] for row in self.exporter.key_findings()]
        self.assertEqual(names, [
            "Most purchased item", "Busiest month", "2015 against 2014",
            "Usual basket", "Strongest link", "Most repeated item",
        ])

    def test_a_later_year_with_fewer_baskets(self):
        # 2014: 2 baskets; 2015: 1 basket, so 50.0% fewer.
        records = []
        for member, date in [(1000, "2014-03-01"), (2000, "2014-03-02"),
                             (1000, "2015-03-01")]:
            records.append({"member_number": member, "date": date,
                            "item": "soda", "quantity": 1})
        self.repository.replace_all_baskets(records)
        findings = self.findings()
        self.assertEqual(findings["2015 against 2014"][0],
                         "50.0% fewer baskets")
        # Every basket holds one item, so there is no pair to name.
        self.assertFalse("Strongest link" in findings)
        self.assertEqual(findings["Usual basket"][0],
                         "1 item, in 100.0% of baskets")
        # Member 1000 bought soda in two baskets.
        self.assertEqual(findings["Most repeated item"][0],
                         "soda, bought again by 1 member")

    def test_one_year_has_no_year_finding(self):
        records = [{"member_number": 1000, "date": "2015-03-01",
                    "item": "soda", "quantity": 1}]
        self.repository.replace_all_baskets(records)
        findings = self.findings()
        self.assertFalse("2015 against 2014" in findings)
        # One basket: nothing bought again, and one basket in words.
        self.assertFalse("Most repeated item" in findings)
        self.assertEqual(findings["Busiest month"][0],
                         "March 2015, 1 basket")

    def test_the_earliest_month_wins_a_tie(self):
        records = []
        for member, date in [(1000, "2015-04-01"), (2000, "2015-04-02"),
                             (1000, "2015-02-01"), (2000, "2015-02-02")]:
            records.append({"member_number": member, "date": date,
                            "item": "soda", "quantity": 1})
        self.repository.replace_all_baskets(records)
        self.assertEqual(self.exporter.busiest_month(),
                         {"month": "2015-02", "baskets": 2})

    def test_the_smaller_size_wins_a_tie(self):
        # One basket of 1 item and one of 2 items.
        records = []
        for member, item in [(1000, "soda"), (2000, "soda"),
                             (2000, "bread")]:
            records.append({"member_number": member, "date": "2015-01-01",
                            "item": item, "quantity": 1})
        self.repository.replace_all_baskets(records)
        self.assertEqual(self.exporter.usual_basket()["size"], 1)

    def test_a_month_in_words(self):
        self.assertEqual(ReportExporter.month_name("2014-05"), "May 2014")
        self.assertEqual(ReportExporter.month_name("2015-12"),
                         "December 2015")

    def test_no_baskets_no_findings(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(self.exporter.key_findings(), [])
        self.assertIsNone(self.exporter.busiest_month())
        self.assertIsNone(self.exporter.usual_basket())
        self.assertIsNone(self.exporter.strongest_link())


class TestDataForAiTools(ReportTestCase):
    """The baskets in the two shapes AI tools read (build log entry
    204). The summary baskets, in member then date order:
        1000 2015-01-10  bread, whole milk
        1000 2015-02-03  eggs, whole milk
        1000 2015-03-20  bread, soda, whole milk
        2000 2015-01-10  bread, soda
        2000 2015-03-01  bread, soda
        3000 2014-12-31  eggs
        4000 2015-03-20  bread, butter, eggs
        5000 2015-02-03  butter
    """

    ITEMS = ["bread", "butter", "eggs", "soda", "whole milk"]

    def test_the_list_has_one_row_per_basket_in_order(self):
        rows = self.exporter.basket_list()
        codes = []
        for row in rows:
            codes.append(row["basket_code"])
        self.assertEqual(codes, [
            "1000_2015-01-10", "1000_2015-02-03", "1000_2015-03-20",
            "2000_2015-01-10", "2000_2015-03-01", "3000_2014-12-31",
            "4000_2015-03-20", "5000_2015-02-03",
        ])
        self.assertEqual(rows[2], {
            "basket_code": "1000_2015-03-20", "member_number": 1000,
            "date": "2015-03-20", "items": "bread;soda;whole milk",
        })
        self.assertEqual(rows[5]["items"], "eggs")

    def test_the_table_has_a_column_for_every_item(self):
        rows = self.exporter.basket_table()
        self.assertEqual(len(rows), 8)
        self.assertEqual(list(rows[0]), ["basket_code"] + self.ITEMS)
        self.assertEqual(rows[6], {
            "basket_code": "4000_2015-03-20", "bread": 1, "butter": 1,
            "eggs": 1, "soda": 0, "whole milk": 0,
        })

    def test_quantities_are_left_out_of_the_table(self):
        # Member 5000 bought 4 butter in one basket: still 1.
        last = self.exporter.basket_table()[7]
        self.assertEqual(last["butter"], 1)

    def test_the_two_shapes_agree(self):
        lists = self.exporter.basket_list()
        tables = self.exporter.basket_table()
        for number in range(len(lists)):
            self.assertEqual(lists[number]["basket_code"],
                             tables[number]["basket_code"])
            held = []
            for item in self.ITEMS:
                if tables[number][item] == 1:
                    held.append(item)
            self.assertEqual(";".join(held), lists[number]["items"])

    def test_both_shapes_write_as_csv(self):
        content = self.exporter.export(
            {"table": self.exporter.basket_table()}, CsvFormat())
        lines = content.decode("utf-8-sig").splitlines()
        self.assertEqual(lines[0],
                         "basket_code,bread,butter,eggs,soda,whole milk")
        self.assertEqual(lines[1], "1000_2015-01-10,1,0,0,0,1")
        self.assertEqual(len(lines), 9)

    def test_no_baskets_give_no_rows(self):
        self.repository.replace_all_baskets([])
        self.assertEqual(self.exporter.basket_list(), [])
        self.assertEqual(self.exporter.basket_table(), [])


class TestReportSections(ReportTestCase):

    def test_every_section_in_order(self):
        self.assertEqual(list(self.exporter.report_sections()), [
            "Totals", "Key findings", "Items", "Most active members",
            "Baskets per member", "Basket sizes", "Baskets per month",
            "Years compared", "Repeat purchases", "Item associations",
            "Most connected items",
        ])

    def test_most_connected_items(self):
        # Only bread + soda is strong (3 baskets, lift 1.6), so each
        # has one strong link; bread is bought with 4 items at all.
        self.assertEqual(
            self.exporter.report_sections()["Most connected items"], [
                {"Item": "bread", "Strong links": 1,
                 "Linked to at all": 4, "Baskets": 5},
                {"Item": "soda", "Strong links": 1,
                 "Linked to at all": 2, "Baskets": 3},
            ])

    def test_totals_and_items(self):
        sections = self.exporter.report_sections()
        self.assertEqual(sections["Totals"], [
            {"Total": "Records", "Count": 23},
            {"Total": "Basket lines", "Count": 16},
            {"Total": "Members", "Count": 5},
            {"Total": "Items", "Count": 5},
            {"Total": "Baskets", "Count": 8},
        ])
        self.assertEqual(sections["Items"][0], {
            "Item": "bread", "Baskets": 5, "Quantity": 5,
            "% of baskets": 62.5,
        })
        self.assertEqual(len(sections["Items"]), 5)

    def test_item_associations_hold_every_pair(self):
        pairs = self.exporter.report_sections()["Item associations"]
        self.assertEqual(len(pairs), 7)
        self.assertEqual(pairs[0], {
            "Item A": "bread", "Item B": "soda", "Baskets together": 3,
            "Support %": 37.5, "Confidence A to B %": 60.0,
            "Confidence B to A %": 100.0, "Lift": 1.6, "Trusted": True,
        })

    def test_the_whole_report_saves_as_one_excel_file(self):
        sections = self.exporter.report_sections()
        content = self.exporter.export(sections, ExcelFormat())
        sheets = pd.read_excel(BytesIO(content), sheet_name=None)
        self.assertEqual(list(sheets), list(sections))

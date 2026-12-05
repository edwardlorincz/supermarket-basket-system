"""Tests for the deliverables script (export_deliverables.py).

Run from the Project folder with:  python -m unittest

The functions that write the text are checked on small made-up
results. The last class checks that the files saved in the deliverables
folder are what the script makes today, so a file cannot be left behind
when the program changes.
"""

import os
import unittest
from io import BytesIO

import pandas as pd

from export_deliverables import (
    CHART_FOLDER,
    AI_LIST_FILE,
    AI_TABLE_FILE,
    BASKETS_FILE,
    EVIDENCE_FILE,
    REPORT_FILE,
    SCHEMA_FILE,
    SQL_FILE,
    basket_lines,
    contents,
    evidence_text,
    item_rows,
    markdown_table,
    schema_text,
    sql_examples_text,
)


class TestMarkdownTable(unittest.TestCase):

    def test_headings_a_line_of_dashes_then_the_rows(self):
        self.assertEqual(
            markdown_table(["Item", "Baskets"],
                           [["bread", 5], ["soda", 3]]),
            "| Item | Baskets |\n"
            "| --- | --- |\n"
            "| bread | 5 |\n"
            "| soda | 3 |\n",
        )

    def test_no_rows_still_gives_the_headings(self):
        self.assertEqual(markdown_table(["Item"], []),
                         "| Item |\n| --- |\n")

    def test_a_bar_inside_a_value_does_not_end_its_cell(self):
        self.assertEqual(markdown_table(["Item"], [["a|b"]]),
                         "| Item |\n| --- |\n| a\\|b |\n")


class TestSqlExamplesText(unittest.TestCase):

    def run_query(self, query):
        """Stand in for run_select: twelve rows for the query named
        long, one for the query named one, three for any other."""
        self.queries_run.append(query)
        rows = [(1,), (2,), (3,)]
        if query == "SELECT long":
            rows = []
            for number in range(12):
                rows.append((number,))
        if query == "SELECT one":
            rows = [(7,)]
        return {"columns": ["n"], "rows": rows}

    def setUp(self):
        self.queries_run = []
        self.text = sql_examples_text(
            {"Short": "SELECT short", "Long": "SELECT long",
             "One": "SELECT one"},
            self.run_query, 10,
        )

    def test_every_query_is_run_once_in_order(self):
        self.assertEqual(self.queries_run,
                         ["SELECT short", "SELECT long", "SELECT one"])

    def test_each_query_is_numbered_named_and_shown_as_sql(self):
        self.assertTrue("\n## 1. Short\n\n```sql\nSELECT short\n```\n"
                        in self.text)
        self.assertTrue("\n## 2. Long\n\n```sql\nSELECT long\n```\n"
                        in self.text)

    def test_a_short_result_is_shown_in_full(self):
        self.assertTrue("| n |\n| --- |\n| 1 |\n| 2 |\n| 3 |\n\n3 rows.\n"
                        in self.text)

    def test_a_long_result_is_cut_and_says_so(self):
        self.assertTrue("| 9 |\n\nThe first 10 of 12 rows.\n" in self.text)
        self.assertFalse("| 10 |" in self.text)

    def test_one_row_is_not_called_rows(self):
        self.assertTrue("| 7 |\n\n1 row.\n" in self.text)


class TestEvidenceText(unittest.TestCase):

    def setUp(self):
        bread = {"item": "bread", "baskets": 1500, "quantity": 1600,
                 "share": 62.5}
        eggs = {"item": "eggs", "baskets": 3, "quantity": 3,
                "share": 0.04}
        everything = {
            "most_purchased": [bread], "least_purchased": [eggs],
            "items": 5, "items_in_range": 5,
            "levels": [[3], [2, 1500], [1]],
            "height": 3, "best_height": 3, "worst_height": 4,
        }
        in_range = {
            "most_purchased": [bread], "least_purchased": [bread],
            "items": 5, "items_in_range": 1, "levels": [[3]],
            "height": 3, "best_height": 3, "worst_height": 4,
        }
        links = {
            "also_bought": [{"item": "soda", "together": 3,
                             "confidence": 0.6, "lift": 1.6}],
            "related": [
                {"item": "soda", "step": 1, "through": "bread",
                 "lift": 1.6},
                {"item": "eggs", "step": 2, "through": "soda",
                 "lift": 2.0},
            ],
            "facts": {"items": 5, "pairs": 1234, "strong_links": 2,
                      "degree": 4},
            "most_connected": [{"item": "soda", "strong_links": 2,
                                "links": 4, "baskets": 1500}],
        }
        self.text = evidence_text(everything, in_range, links, "bread",
                                  1000, 2000, 2)

    def test_the_tree_facts(self):
        self.assertTrue("| Nodes (different counts) | 4 |" in self.text)
        self.assertTrue("| Levels in this tree | 3 |" in self.text)
        self.assertTrue("| Fewest levels possible | 3 |" in self.text)

    def test_only_the_levels_asked_for_are_written(self):
        self.assertTrue("| 1 | 3 |\n| 2 | 2, 1,500 |\n" in self.text)
        self.assertFalse("| 3 | 1 |" in self.text)

    def test_the_range_search_says_its_range_and_what_it_found(self):
        self.assertTrue(
            "Range search: items in 1,000 to 2,000 baskets." in self.text)
        self.assertTrue("It finds 1 of the 5 items" in self.text)

    def test_the_graph_facts_and_the_search(self):
        self.assertTrue(
            "| Pairs bought together at least once (links) | 1,234 |"
            in self.text)
        self.assertTrue("| Items bought with bread at least once | 4 |"
                        in self.text)
        self.assertTrue("| soda | 1 | bread | 1.6 |\n"
                        "| eggs | 2 | soda | 2.0 |\n" in self.text)

    def test_the_most_connected_items(self):
        self.assertTrue("| Item | Strong links | Linked to at all | "
                        "Baskets |" in self.text)
        self.assertTrue("| soda | 2 | 4 | 1,500 |" in self.text)

    def test_item_rows_write_a_tiny_share_in_words(self):
        self.assertEqual(
            item_rows([{"item": "bread", "baskets": 1500, "share": 62.5},
                       {"item": "eggs", "baskets": 3, "share": 0.04}]),
            [["bread", "1,500", "62.5%"], ["eggs", "3", "under 0.1%"]],
        )


class TestSavedFiles(unittest.TestCase):
    """The files in the deliverables folder are what the script makes
    now. If one of these fails, run export_deliverables.py again."""

    made = None

    def setUp(self):
        # Making the contents loads the whole dataset, so it is done
        # once and kept for the other tests in this class.
        if TestSavedFiles.made is None:
            TestSavedFiles.made = contents()

    def saved(self, path):
        """Return the text of one saved file."""
        with open(path, encoding="utf-8") as file:
            return file.read()

    def test_the_schema_file(self):
        self.assertEqual(self.saved(SCHEMA_FILE),
                         schema_text(self.made["statements"]))

    def test_the_cleaned_dataset_file(self):
        lines = basket_lines(self.made["baskets"])
        saved = pd.read_csv(BASKETS_FILE)
        self.assertEqual(len(saved), len(lines))
        self.assertEqual(len(saved), 38006)
        self.assertEqual(int(saved["quantity"].sum()),
                         self.made["rows_received"])
        self.assertEqual(saved.iloc[0]["basket_code"],
                         lines[0]["basket_code"])

    def test_the_sql_examples_file(self):
        self.assertEqual(self.saved(SQL_FILE), self.made["sql"])
        self.assertEqual(self.made["sql"].count("\n## "), 6)

    def test_the_structure_evidence_file(self):
        self.assertEqual(self.saved(EVIDENCE_FILE), self.made["evidence"])
        self.assertTrue("| Levels in this tree | 8 |"
                        in self.made["evidence"])

    def test_the_two_files_for_ai_tools(self):
        for path, made in [(AI_LIST_FILE, self.made["ai_list"]),
                           (AI_TABLE_FILE, self.made["ai_table"])]:
            with open(path, "rb") as file:
                self.assertEqual(file.read(), made, path)
        table = pd.read_csv(AI_TABLE_FILE)
        self.assertEqual(table.shape, (14963, 168))
        # Each basket's ones add up to its different items: 38,006 lines.
        self.assertEqual(int(table.drop(columns="basket_code").sum().sum()),
                         38006)
        lists = pd.read_csv(AI_LIST_FILE)
        self.assertEqual(len(lists), 14963)
        self.assertEqual(list(lists["basket_code"]),
                         list(table["basket_code"]))

    def test_the_four_chart_files_are_there(self):
        for name in self.made["charts"]:
            path = os.path.join(CHART_FOLDER, name)
            self.assertTrue(os.path.getsize(path) > 0, name)

    def test_the_charts_show_the_whole_dataset(self):
        charts = self.made["charts"]
        items = charts["most-purchased-items.png"]
        # Most purchased last, so it is drawn at the top.
        self.assertEqual(items[3][-1], "whole milk")
        self.assertEqual(items[4][-1], 2363)
        months = charts["baskets-per-month.png"]
        self.assertEqual(len(months[3]), 24)
        self.assertEqual(sum(months[4]), 14963)
        sizes = charts["basket-sizes.png"]
        self.assertEqual(sum(sizes[4]), 14963)
        self.assertEqual(len(charts["most-active-members.png"][3]), 10)

    def test_the_full_report_file_has_the_same_sheets(self):
        # An Excel file holds the time it was made, so the two are
        # compared sheet by sheet, not byte by byte.
        saved = pd.read_excel(REPORT_FILE, sheet_name=None)
        made = pd.read_excel(BytesIO(self.made["report"]), sheet_name=None)
        self.assertEqual(list(saved), list(made))
        self.assertEqual(len(saved), 11)
        for name in made:
            self.assertTrue(saved[name].equals(made[name]), name)

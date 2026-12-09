"""Turning tables into files the user can download.

This follows the Strategy pattern (Software Design lecture), in the
shape of the OOP lab's DataExporter: ExportFormat is an abstract base
class with one subclass for each kind of file, CsvFormat and
ExcelFormat. ReportExporter is given whichever format is wanted and
uses it, without needing to know how that format works. A new format
would be one new subclass, with no change to ReportExporter.

Files are made with pandas, as the Python bootcamp teaches (to_csv and
to_excel). In the program, pandas is used only here, for writing;
loading and cleaning the dataset use the project's own code. (The
export_deliverables.py script, which is not part of the program, also
writes its CSV file with pandas.) Nothing is written to disk: the
contents are handed to the page, which gives them to the browser.

ReportExporter also gathers the report itself: the key findings shown
on the Overview page, and every section of the full report. And it
lays the baskets out in the two shapes AI tools read (basket_list and
basket_table, build log entry 204).
"""

from abc import ABC, abstractmethod
from io import BytesIO

import pandas as pd

from basket_system.basket_analytics import BasketAnalytics
from basket_system.filter import Filter


class ReportExporterError(Exception):
    """Raised when a file cannot be made from the tables given."""


class ExportFormat(ABC):
    """One kind of file. Each subclass says how its file is made."""

    # The end of the file's name, and what the browser is told it is.
    extension = ""
    mime_type = ""

    @abstractmethod
    def file_content(self, sections):
        """Return the file, as bytes, made from sections.

        sections is a dictionary of name: rows, where rows is a list of
        dictionaries, one per row, all with the same keys.
        """


class CsvFormat(ExportFormat):
    """A CSV file: one table, values separated by commas."""

    extension = "csv"
    mime_type = "text/csv"

    def file_content(self, sections):
        """Return one section as CSV.

        Raises ReportExporterError if sections holds more or fewer than
        one table, because a CSV file holds one table.
        """
        if len(sections) != 1:
            raise ReportExporterError(
                "A CSV file holds one table, not " + str(len(sections))
                + "; choose one section"
            )
        for name in sections:
            text = pd.DataFrame(sections[name]).to_csv(index=False)
        # utf-8-sig, so Excel shows every character correctly when the
        # file is opened there.
        return text.encode("utf-8-sig")


class ExcelFormat(ExportFormat):
    """An Excel file: every section on a sheet of its own."""

    extension = "xlsx"
    mime_type = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    def file_content(self, sections):
        """Return every section as one Excel file, a sheet each.

        The file is built in memory (io.BytesIO is beyond the lecture
        materials; agreed as an exception, build log entry 127), so it
        can be handed straight to the browser.
        """
        memory = BytesIO()
        with pd.ExcelWriter(memory, engine="openpyxl") as writer:
            for name in sections:
                pd.DataFrame(sections[name]).to_excel(
                    writer, sheet_name=name, index=False
                )
        return memory.getvalue()


class ReportExporter:
    """Makes files from tables, in whichever format it is given, and
    gathers the key findings and the full report."""

    # Every figure in the report comes from the whole dataset: the
    # filters on Records, Statistics and Item links do not apply to
    # exports.
    WHOLE_DATASET = Filter()

    # The mark between the items of one basket in basket_list.
    # InputValidator refuses an item name holding it.
    ITEM_SEPARATOR = ";"

    def __init__(self, basket_analytics, algorithm_service,
                 basket_repository):
        """Remember the classes the report's figures come from, and the
        repository the baskets are read from."""
        self._analytics = basket_analytics
        self._algorithms = algorithm_service
        self._repository = basket_repository

    def export(self, sections, export_format):
        """Return sections as a file, made by export_format.

        This is the Strategy pattern: export_format is a CsvFormat or an
        ExcelFormat, and the exporter does not need to know which.
        """
        return export_format.file_content(sections)

    def basket_list(self):
        """Return every basket as one row, for association rule mining.

        Each row is {"basket_code", "member_number", "date", "items"},
        where items are the basket's items in name order, joined by
        ITEM_SEPARATOR. This is the shape tools that find item rules,
        such as the Apriori algorithm, read: one basket, the items in
        it. Baskets are in member order, then date order.
        """
        rows = []
        for basket in self._baskets_in_order():
            names = []
            for line in basket["items"]:
                names.append(line["item"])
            rows.append({
                "basket_code": basket["basket_code"],
                "member_number": basket["member_number"],
                "date": basket["date"],
                "items": self.ITEM_SEPARATOR.join(names),
            })
        return rows

    def basket_table(self):
        """Return every basket as one row of 0s and 1s, for
        machine-learning libraries.

        Each row has "basket_code", then one value for every item in at
        least one basket (BasketRepository.item_names), in name order:
        1 if the basket holds the item and
        0 if it does not. How many of an item were bought is left out;
        these tools ask only whether an item is in a basket. Baskets
        are in the same order as basket_list.
        """
        names = self._repository.item_names()
        rows = []
        for basket in self._baskets_in_order():
            row = {"basket_code": basket["basket_code"]}
            for name in names:
                row[name] = 0
            for line in basket["items"]:
                row[line["item"]] = 1
            rows.append(row)
        return rows

    def _baskets_in_order(self):
        """Return every basket, in member order, then date order."""
        baskets = self._repository.find_baskets(self.WHOLE_DATASET)
        # Member numbers always have four digits (InputValidator) and
        # dates are written year first, so the text "member date" sorts
        # in member order, then date order.
        return sorted(baskets, key=lambda basket: (
            str(basket["member_number"]) + " " + basket["date"]))

    def key_findings(self):
        """Return the headline findings from the whole dataset.

        Each is {"Finding", "Result", "Where to look"}. They are the six
        findings the Overview shows as cards, in the same order: the
        most purchased item, the busiest month, the latest year against
        the first, the usual basket size, the strongest link and the
        item most bought again. A finding the data cannot give (one
        year only, no trusted pair, no repeat purchase) is left out.
        Empty when there are no baskets.
        """
        items = self._algorithms.all_items(self.WHOLE_DATASET)
        if len(items) == 0:
            return []
        findings = [
            self._finding("Most purchased item",
                          items[0]["item"] + ", in " + str(items[0]["share"])
                          + "% of baskets", "Statistics"),
        ]

        busiest = self.busiest_month()
        findings.append(self._finding(
            "Busiest month",
            self.month_name(busiest["month"]) + ", "
            + self._baskets(busiest["baskets"]), "Statistics"))

        comparison = self._analytics.compare_years(self.WHOLE_DATASET)
        years = comparison["years"]
        if len(years) > 1:
            first = comparison["totals"][years[0]]
            last = comparison["totals"][years[-1]]
            findings.append(self._finding(
                years[-1] + " against " + years[0],
                self._analytics.percent_change_text(first, last)
                + " baskets", "Statistics"))

        usual = self.usual_basket()
        findings.append(self._finding(
            "Usual basket",
            self._items(usual["size"]) + ", in " + str(usual["share"])
            + "% of baskets", "Statistics"))

        strongest = self.strongest_link()
        if strongest is not None:
            findings.append(self._finding(
                "Strongest link",
                strongest["first"] + " with " + strongest["second"]
                + ", lift " + str(strongest["lift"]), "Item links"))

        repeats = self._analytics.repeat_purchases(self.WHOLE_DATASET, 1)
        if len(repeats["items"]) > 0:
            top = repeats["items"][0]
            findings.append(self._finding(
                "Most repeated item",
                top["item"] + ", bought again by "
                + self._members(top["members"]), "Statistics"))
        return findings

    def busiest_month(self):
        """Return the month with the most baskets, {"month", "baskets"},
        such as {"month": "2014-05", "baskets": 711}; the earliest wins
        a tie. None when there are no baskets."""
        busiest = None
        months = self._analytics.activity(self.WHOLE_DATASET,
                                          BasketAnalytics.MONTH)
        for row in months:
            if busiest is None or row["baskets"] > busiest["baskets"]:
                busiest = row
        return busiest

    def usual_basket(self):
        """Return the basket size most baskets have, {"size", "baskets",
        "share"}; the smaller size wins a tie. None when there are no
        baskets."""
        usual = None
        sizes = self._analytics.basket_size_summary(self.WHOLE_DATASET)
        for row in sizes["per_size"]:
            if usual is None or row["baskets"] > usual["baskets"]:
                usual = row
        return usual

    def strongest_link(self):
        """Return the strongest trusted link: the pair with the highest
        lift among pairs bought together in at least the minimum number
        of baskets (see AlgorithmService.item_associations). Pairs come
        most common first and the first met is kept. None when no pair
        is trusted."""
        strongest = None
        for pair in self._algorithms.item_associations():
            if pair["trusted"]:
                if strongest is None or pair["lift"] > strongest["lift"]:
                    strongest = pair
        return strongest

    @staticmethod
    def month_name(month):
        """Return a month written "2014-05" as words: "May 2014"."""
        return Filter.MONTHS[int(month[5:7]) - 1] + " " + month[:4]

    def _items(self, count):
        """Return count as words: "1 item" or "2 items"."""
        if count == 1:
            return "1 item"
        return str(count) + " items"

    def _members(self, count):
        """Return count as words: "1 member" or "459 members"."""
        if count == 1:
            return "1 member"
        return str(count) + " members"

    def _baskets(self, count):
        """Return count as words: "1 basket" or "222 baskets"."""
        if count == 1:
            return "1 basket"
        return str(count) + " baskets"

    def report_sections(self):
        """Return every section of the full report, from the whole
        dataset, as a dictionary of sheet name: rows."""
        everything = self.WHOLE_DATASET
        totals = self._analytics.filter_totals(everything)
        sections = {
            "Totals": [
                {"Total": "Records", "Count": totals["records"]},
                {"Total": "Basket lines", "Count": totals["basket_lines"]},
                {"Total": "Members", "Count": totals["members"]},
                {"Total": "Items", "Count": totals["items"]},
                {"Total": "Baskets", "Count": totals["baskets"]},
            ],
            "Key findings": self.key_findings(),
        }

        rows = []
        for item in self._algorithms.all_items(everything):
            rows.append({"Item": item["item"], "Baskets": item["baskets"],
                         "Quantity": item["quantity"],
                         "% of baskets": item["share"]})
        sections["Items"] = rows

        rows = []
        for member in self._analytics.most_active_members(everything, 20):
            rows.append({"Member": member["member_number"],
                         "Baskets": member["baskets"],
                         "Items bought": member["items_bought"]})
        sections["Most active members"] = rows

        rows = []
        for row in self._analytics.baskets_per_member(everything):
            rows.append({"Baskets": row["baskets"],
                         "Members": row["members"],
                         "% of members": row["share"]})
        sections["Baskets per member"] = rows

        rows = []
        summary = self._analytics.basket_size_summary(everything)
        for row in summary["per_size"]:
            rows.append({"Different items": row["size"],
                         "Baskets": row["baskets"],
                         "% of baskets": row["share"]})
        sections["Basket sizes"] = rows

        rows = []
        for row in self._analytics.activity(everything,
                                            BasketAnalytics.MONTH):
            rows.append({"Month": row["month"], "Baskets": row["baskets"]})
        sections["Baskets per month"] = rows

        comparison = self._analytics.compare_years(everything)
        rows = []
        for row in comparison["months"]:
            line = {"Month": row["month"]}
            for year in comparison["years"]:
                line[year] = row["baskets"].get(year)
            line["Change %"] = row["change"]
            rows.append(line)
        sections["Years compared"] = rows

        rows = []
        repeats = self._analytics.repeat_purchases(everything, 20)
        for row in repeats["items"]:
            rows.append({"Item": row["item"],
                         "Members who bought it again": row["members"]})
        sections["Repeat purchases"] = rows

        # Most common pairs first, so this also holds the common item
        # combinations.
        rows = []
        for pair in self._algorithms.item_associations():
            rows.append({
                "Item A": pair["first"],
                "Item B": pair["second"],
                "Baskets together": pair["together"],
                "Support %": pair["share"],
                "Confidence A to B %": pair["confidence first to second"],
                "Confidence B to A %": pair["confidence second to first"],
                "Lift": pair["lift"],
                "Trusted": pair["trusted"],
            })
        sections["Item associations"] = rows

        rows = []
        for item in self._algorithms.most_connected_items(20):
            rows.append({"Item": item["item"],
                         "Strong links": item["strong_links"],
                         "Linked to at all": item["links"],
                         "Baskets": item["baskets"]})
        sections["Most connected items"] = rows
        return sections

    def _finding(self, finding, result, where):
        """Return one key finding as a table row."""
        return {"Finding": finding, "Result": result, "Where to look": where}

"""Makes the files the brief asks to be submitted.

Run from the Project folder with:  python export_deliverables.py

1. deliverables/schema.sql: the statements that make the database's
   four tables and two indexes, read back from a database the program
   has just made (DatabaseManager.schema), so the file cannot differ
   from the schema the program really uses.
2. deliverables/cleaned-baskets.csv: the cleaned dataset, one row per
   basket line (basket code, member, date, item, quantity), in member
   and date order. It is made by the program's own classes: DataLoader
   reads the file, DataCleaner cleans it and BasketRepository stores it
   and reads it back.
3. deliverables/sql-examples.md: the example queries on the SQL queries
   page, each with the result the program gives for it.
4. deliverables/full-report.xlsx: the full report the Export page
   gives, one sheet for each section.
5. deliverables/structure-evidence.md: what the search tree and the
   item graph give for the whole dataset: the tree's shape, its
   rankings and a range search; the graph's size and the breadth-first
   search from one item.
6. deliverables/baskets-for-ai-list.csv and
7. deliverables/baskets-for-ai-table.csv: every basket in the two
   shapes AI tools read, the same files the Export page gives (one row
   per basket with its items, and one row per basket with a 0 or 1 for
   each item).
8. deliverables/charts/: four example charts of the whole dataset, the
   ones the brief names: the most purchased items, baskets per month,
   basket sizes and the most active members. The pages draw the same
   figures with Altair; these are drawn with matplotlib (the CUDA and
   GPU tutorial notebook) so they can be saved as images (plt.savefig,
   agreed as an exception for timing.py, build log entry 132).

Each file is made by the same calls the pages make, so it shows what
the program really does. Everything is done in a temporary database, so
the program's own database is never touched. Like timing.py, this
script is for the submission only; the program does not use it (build
log entries 177, 197 and 204).
"""

import os
import tempfile

import matplotlib.pyplot as plt
import pandas as pd

from basket_system.algorithm_service import AlgorithmService
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.pages.sql_page import SqlPage
from basket_system.report_exporter import (
    CsvFormat,
    ExcelFormat,
    ReportExporter,
)
from basket_system.settings import Settings
from basket_system.statistics_queries import StatisticsQueries


FOLDER = "deliverables"
CHART_FOLDER = os.path.join(FOLDER, "charts")
# How many bars the item and member charts show.
CHART_BARS = 10
# The program's own colours (build log entries 148 and 178).
CHART_COLOUR = "#4D8DFF"
DARK_STYLE = {
    "figure.facecolor": "#101216",
    "axes.facecolor": "#101216",
    "savefig.facecolor": "#101216",
    "axes.edgecolor": "#262A33",
    "axes.labelcolor": "#ECEDEF",
    "axes.titlecolor": "#ECEDEF",
    "xtick.color": "#ECEDEF",
    "ytick.color": "#ECEDEF",
    "text.color": "#ECEDEF",
    "grid.color": "#262A33",
}
SCHEMA_FILE = os.path.join(FOLDER, "schema.sql")
BASKETS_FILE = os.path.join(FOLDER, "cleaned-baskets.csv")
SQL_FILE = os.path.join(FOLDER, "sql-examples.md")
REPORT_FILE = os.path.join(FOLDER, "full-report.xlsx")
EVIDENCE_FILE = os.path.join(FOLDER, "structure-evidence.md")
AI_LIST_FILE = os.path.join(FOLDER, "baskets-for-ai-list.csv")
AI_TABLE_FILE = os.path.join(FOLDER, "baskets-for-ai-table.csv")
SCHEMA_HEADING = (
    "-- The database schema of the Supermarket Basket Data Management and\n"
    "-- AI-Ready Analytics System (SQLite): four tables and two indexes.\n"
    "-- Made by export_deliverables.py from a database the program had\n"
    "-- just created, so it matches the program exactly.\n"
)
# The last section of structure-evidence.md: why each structure suits
# the baskets, and what each operation costs (Big-O).
WHY_AND_COST = (
    '\n## 3. Why these structures, and what they cost\n\n**The g'
    'raph.** Bought together is a link between two items, and'
    ' it works both ways, so the items and their links are a '
    'graph: each item a node, each pair a link weighted by th'
    'e baskets that hold both. "Customers who bought this als'
    'o bought" is then the item\'s neighbours, and "related it'
    'ems" is a question of what can be reached in a few steps'
    ', which is what a breadth-first search answers, nearest '
    'first.\n\n**The tree.** The item lists are ordered by how '
    'many baskets each item is in, and the page asks for a ra'
    'nge of counts (items in 100 to 200 baskets). A binary se'
    'arch tree keeps the counts in order and can skip every b'
    'ranch outside the range, where a plain list would be rea'
    'd from end to end.\n\n| What | Cost | Why |\n| --- | --- | '
    '--- |\n| Add one basket of k items to the graph | O(k squ'
    'ared) | every pair of its items gains 1; most baskets ho'
    'ld 2 or 3 items |\n| Look up the weight of a link | O(1) '
    '| a dictionary of dictionaries |\n| List the d items boug'
    'ht with an item | O(d) | its own dictionary is read once'
    ' |\n| Breadth-first search for related items | O(items + '
    'links) | each item joins the queue once and each link is'
    ' looked at once from each end |\n| Add one count to the t'
    'ree | O(h), h levels | one path down from the top |\n| Bu'
    'ild the tree from n counts (`fill`) | O(n log n) | the c'
    'ounts are sorted once, then added middle first, which ke'
    'eps h near log n |\n| Walk every node in order | O(n) | e'
    'ach node is added to one list once |\n| Range search givi'
    'ng k nodes | O(h + k) | at most two paths down, and each'
    ' answer added once |\n'
)
# A query's result is cut to this many rows in sql-examples.md.
ROWS_SHOWN = 11
# What structure-evidence.md shows: the item the searches start from,
# the range of the range search, and how long each list is.
EVIDENCE_ITEM = "whole milk"
RANGE_LOW = 500
RANGE_HIGH = 1000
LIST_LENGTH = 5
# How many levels of the tree are written out.
LEVELS_SHOWN = 3


def basket_lines(baskets):
    """Return one row per basket line, in member and date order.

    baskets is the list BasketRepository.find_baskets gives; each
    basket's items are already in name order.
    """
    # Member numbers always have four digits (InputValidator) and dates
    # are written year first, so the text "member date" sorts in member
    # order, then date order.
    in_order = sorted(baskets, key=lambda basket: (
        str(basket["member_number"]) + " " + basket["date"]))
    rows = []
    for basket in in_order:
        for line in basket["items"]:
            rows.append({
                "basket_code": basket["basket_code"],
                "member_number": basket["member_number"],
                "date": basket["date"],
                "item": line["item"],
                "quantity": line["quantity"],
            })
    return rows


def schema_text(statements):
    """Return the schema file's text: the heading, then each statement
    ending in a semicolon, with a blank line between them."""
    text = SCHEMA_HEADING
    for statement in statements:
        text = text + "\n" + statement.strip() + ";\n"
    return text


def markdown_table(headings, rows):
    """Return a table written in Markdown, as text ending in a new line.

    headings is a list of column names and rows a list of rows, each a
    list of values in the same order. A "|" inside a value would end
    its cell early, so it is written with a backslash in front.
    """
    lines = ["| " + " | ".join(headings) + " |"]
    dashes = []
    for _ in headings:
        dashes.append("---")
    lines.append("| " + " | ".join(dashes) + " |")
    for row in rows:
        cells = []
        for value in row:
            cells.append(str(value).replace("|", "\\|"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def sql_examples_text(examples, run_query, rows_shown):
    """Return the text of sql-examples.md.

    examples is {name: query}, as on the SQL queries page. run_query is
    a function that takes a query and returns {"columns", "rows"}, as
    BasketRepository.run_select does. Each result is cut to rows_shown
    rows, with a line saying how many rows there were.
    """
    text = (
        "# Example SQL queries and their outputs\n\n"
        "These are the example queries on the program's SQL queries "
        "page, run on the whole cleaned dataset. Made by "
        "`export_deliverables.py` through the same call the page "
        "makes, so each output is what the program shows.\n"
    )
    number = 0
    for name in examples:
        number = number + 1
        result = run_query(examples[name])
        total = len(result["rows"])
        text = text + "\n## " + str(number) + ". " + name + "\n\n"
        text = text + "```sql\n" + examples[name] + "\n```\n\n"
        text = text + markdown_table(result["columns"],
                                     result["rows"][:rows_shown])
        if total == 1:
            text = text + "\n1 row.\n"
        elif total > rows_shown:
            text = (text + "\nThe first " + str(rows_shown) + " of "
                    + format(total, ",") + " rows.\n")
        else:
            text = text + "\n" + str(total) + " rows.\n"
    return text


def item_rows(items):
    """Return the rows for a table of ranked items.

    A share that rounds to nothing is written "under 0.1%", as the
    Statistics page writes it.
    """
    rows = []
    for item in items:
        share = str(item["share"]) + "%"
        if item["share"] < 0.1:
            share = "under 0.1%"
        rows.append([item["item"], format(item["baskets"], ","), share])
    return rows


def evidence_text(everything, in_range, links, item, low, high,
                  levels_shown):
    """Return the text of structure-evidence.md.

    everything and in_range are what AlgorithmService.item_statistics
    gives for every item and for the items in low to high baskets;
    links is what item_links gives for item.
    """
    item_headings = ["Item", "Baskets", "Share of baskets"]
    text = (
        "# Evidence of the data structures and the algorithm\n\n"
        "What the program's search tree and item graph give for the "
        "whole cleaned dataset. Made by `export_deliverables.py` "
        "through the same calls the Statistics and Item links pages "
        "make (`AlgorithmService.item_statistics` and `item_links`).\n"
        "\n## 1. The search tree (`SearchTree`)\n\n"
        "A binary search tree of the items, ordered by how many "
        "baskets each is in. Items in the same number of baskets "
        "share a node.\n\n"
    )
    text = text + markdown_table(["Fact", "Value"], [
        ["Items", everything["items"]],
        ["Nodes (different counts)", everything["worst_height"]],
        ["Levels in this tree", everything["height"]],
        ["Fewest levels possible", everything["best_height"]],
        ["Levels if the counts were added in sorted order",
         everything["worst_height"]],
    ])
    text = text + "\nThe top of the tree, level by level:\n\n"
    level_rows = []
    for number in range(len(everything["levels"])):
        if number == levels_shown:
            break
        counts = []
        for count in everything["levels"][number]:
            counts.append(format(count, ","))
        level_rows.append([number + 1, ", ".join(counts)])
    text = text + markdown_table(["Level", "Counts"], level_rows)
    text = (text + "\nMost purchased (the in-order walk, read from its "
            "end):\n\n")
    text = text + markdown_table(item_headings,
                                 item_rows(everything["most_purchased"]))
    text = (text + "\nLeast purchased (the in-order walk, read from "
            "its start):\n\n")
    text = text + markdown_table(item_headings,
                                 item_rows(everything["least_purchased"]))
    text = (
        text + "\nRange search: items in " + format(low, ",") + " to "
        + format(high, ",") + " baskets. The search opens only the "
        "branches that can hold such a count. It finds "
        + str(in_range["items_in_range"]) + " of the "
        + str(in_range["items"]) + " items; the most purchased of "
        "them:\n\n"
    )
    text = text + markdown_table(item_headings,
                                 item_rows(in_range["most_purchased"]))

    facts = links["facts"]
    text = (
        text + "\n## 2. The item graph (`ItemGraph`) and the "
        "breadth-first search\n\n"
        "Each item is a node. Two items are joined when a basket "
        "holds both, and the weight of the link is how many baskets "
        "do.\n\n"
    )
    text = text + markdown_table(["Fact", "Value"], [
        ["Items (nodes)", facts["items"]],
        ["Pairs bought together at least once (links)",
         format(facts["pairs"], ",")],
        ["Strong links (the ones the search follows)",
         facts["strong_links"]],
        ["Items bought with " + item + " at least once",
         facts["degree"]],
    ])
    text = (text + "\nBought with " + item + " more often than chance "
            "(highest lift first):\n\n")
    bought_rows = []
    for row in links["also_bought"]:
        bought_rows.append([row["item"], row["together"], row["lift"]])
    text = text + markdown_table(["Item", "Baskets together", "Lift"],
                                 bought_rows)
    text = (
        text + "\nBreadth-first search from " + item + " over the "
        "strong links. Step 1 items are linked to " + item
        + " itself; step 2 items are linked to a step 1 item.\n\n"
    )
    related_rows = []
    for row in links["related"]:
        related_rows.append([row["item"], row["step"], row["through"],
                             row["lift"]])
    text = text + markdown_table(
        ["Item", "Step", "Reached through", "Lift of that link"],
        related_rows)
    text = (
        text + "\nThe most connected items: those with the most strong "
        "links. Counted over every link instead, the best-sellers would "
        "simply come first.\n\n"
    )
    connected_rows = []
    for row in links["most_connected"]:
        connected_rows.append([row["item"], row["strong_links"],
                               row["links"], format(row["baskets"], ",")])
    text = text + markdown_table(
        ["Item", "Strong links", "Linked to at all", "Baskets"],
        connected_rows)
    return text + WHY_AND_COST


def chart_data(analytics, algorithms):
    """Return what the four charts show, from the whole dataset.

    A dictionary of chart file name: (title, x label, y label, labels,
    values, kind), where kind is "bar", "barh" or "line".
    """
    everything = Filter()
    items = algorithms.item_statistics(everything, None, None, CHART_BARS)
    item_names = []
    item_counts = []
    # Most purchased first at the top of a sideways bar chart.
    for row in reversed(items["most_purchased"]):
        item_names.append(row["item"])
        item_counts.append(row["baskets"])

    months = []
    month_counts = []
    for row in analytics.activity(everything, BasketAnalytics.MONTH):
        months.append(row["month"])
        month_counts.append(row["baskets"])

    sizes = []
    size_counts = []
    for row in analytics.basket_size_summary(everything)["per_size"]:
        sizes.append(str(row["size"]))
        size_counts.append(row["baskets"])

    members = []
    member_counts = []
    for row in reversed(analytics.most_active_members(everything,
                                                      CHART_BARS)):
        members.append(str(row["member_number"]))
        member_counts.append(row["baskets"])

    return {
        "most-purchased-items.png": (
            "The " + str(CHART_BARS) + " most purchased items", "Baskets",
            "", item_names, item_counts, "barh"),
        "baskets-per-month.png": (
            "Baskets per month", "", "Baskets", months, month_counts,
            "line"),
        "basket-sizes.png": (
            "Basket sizes", "Different items in the basket", "Baskets",
            sizes, size_counts, "bar"),
        "most-active-members.png": (
            "The " + str(CHART_BARS) + " most active members", "Baskets",
            "Member", members, member_counts, "barh"),
    }


def save_chart(path, chart):
    """Draw one chart from chart_data and save it at path."""
    title, x_label, y_label, labels, values, kind = chart
    with plt.style.context(DARK_STYLE):
        figure, axes = plt.subplots(figsize=(9, 5))
        if kind == "barh":
            axes.barh(labels, values, color=CHART_COLOUR)
        elif kind == "bar":
            axes.bar(labels, values, color=CHART_COLOUR)
        else:
            axes.plot(labels, values, color=CHART_COLOUR, marker="o")
            # Every third month named, so the labels do not overlap.
            axes.set_xticks(range(0, len(labels), 3))
            axes.set_xticklabels(labels[::3])
        axes.set_title(title)
        axes.set_xlabel(x_label)
        axes.set_ylabel(y_label)
        axes.grid(True, axis="x" if kind == "barh" else "y")
        axes.set_axisbelow(True)
        figure.tight_layout()
        figure.savefig(path, dpi=150)
        plt.close(figure)


def contents():
    """Load, clean and store the dataset in a temporary database and
    return what goes into the files, as a dictionary.

    "statements" and "baskets" are for the schema and the cleaned
    dataset; "sql" and "evidence" are the text of the two Markdown
    files; "report", "ai_list" and "ai_table" are the bytes of the
    Excel file and the two files for AI tools; "charts" is what the
    four charts show (chart_data); "rows_received" is how many rows
    the dataset file had.
    """
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    validator = InputValidator()
    cleaner = DataCleaner(validator, settings.date_format)
    records = cleaner.clean(rows)

    with tempfile.TemporaryDirectory() as folder:
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(
            os.path.join(folder, "deliverables.db")
        )
        repository = BasketRepository(manager)
        repository.replace_all_baskets(records)
        queries = StatisticsQueries(manager)
        algorithms = AlgorithmService(repository, queries, validator,
                                      settings)
        analytics = BasketAnalytics(queries, validator)
        exporter = ReportExporter(analytics, algorithms, repository)
        made = {
            "statements": manager.schema(),
            "baskets": repository.find_baskets(Filter()),
            "sql": sql_examples_text(SqlPage.EXAMPLE_QUERIES,
                                     repository.run_select, ROWS_SHOWN),
            "report": exporter.export(exporter.report_sections(),
                                      ExcelFormat()),
            "evidence": evidence_text(
                algorithms.item_statistics(Filter(), None, None,
                                           LIST_LENGTH),
                algorithms.item_statistics(Filter(), RANGE_LOW,
                                           RANGE_HIGH, LIST_LENGTH),
                algorithms.item_links(EVIDENCE_ITEM, LIST_LENGTH),
                EVIDENCE_ITEM, RANGE_LOW, RANGE_HIGH, LEVELS_SHOWN,
            ),
            "ai_list": exporter.export(
                {"list": exporter.basket_list()}, CsvFormat()),
            "ai_table": exporter.export(
                {"table": exporter.basket_table()}, CsvFormat()),
            "charts": chart_data(analytics, algorithms),
            "rows_received": cleaner.rows_received,
        }
        DatabaseManager.forget_instance()
    return made


def main():
    """Make the files and say what was saved."""
    made = contents()
    statements = made["statements"]
    baskets = made["baskets"]
    lines = basket_lines(baskets)
    os.makedirs(FOLDER, exist_ok=True)
    with open(SCHEMA_FILE, "w", encoding="utf-8") as file:
        file.write(schema_text(statements))
    pd.DataFrame(lines).to_csv(BASKETS_FILE, index=False)
    with open(SQL_FILE, "w", encoding="utf-8") as file:
        file.write(made["sql"])
    with open(REPORT_FILE, "wb") as file:
        file.write(made["report"])
    with open(EVIDENCE_FILE, "w", encoding="utf-8") as file:
        file.write(made["evidence"])
    with open(AI_LIST_FILE, "wb") as file:
        file.write(made["ai_list"])
    with open(AI_TABLE_FILE, "wb") as file:
        file.write(made["ai_table"])
    os.makedirs(CHART_FOLDER, exist_ok=True)
    for name in made["charts"]:
        save_chart(os.path.join(CHART_FOLDER, name), made["charts"][name])

    quantities = 0
    for line in lines:
        quantities = quantities + line["quantity"]
    print("Schema saved: " + SCHEMA_FILE + " (" + str(len(statements))
          + " statements)")
    print("Cleaned dataset saved: " + BASKETS_FILE)
    print("  " + str(len(lines)) + " basket lines in " + str(len(baskets))
          + " baskets; quantities add up to " + str(quantities)
          + ", the rows in the dataset file ("
          + str(made["rows_received"]) + ")")
    print("SQL examples saved: " + SQL_FILE + " ("
          + str(len(SqlPage.EXAMPLE_QUERIES)) + " queries)")
    print("Full report saved: " + REPORT_FILE)
    print("Structure evidence saved: " + EVIDENCE_FILE)
    print("Files for AI tools saved: " + AI_LIST_FILE + ", "
          + AI_TABLE_FILE)
    print("Charts saved in " + CHART_FOLDER + ": "
          + ", ".join(made["charts"]))


if __name__ == "__main__":
    main()

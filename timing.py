"""Timing evidence for the report's Big-O claims.

Run from the Project folder with:  python timing.py

Four experiments, each at growing sizes, timed with time.time() as the
algorithms lecture shows, repeated and averaged. The times are printed
as a table and drawn as a chart; both are saved in the deliverables
folder, which is made if it is not there (plt.savefig is beyond the
lecture materials; agreed as an exception for this script, build log
entry 132).

1. Merging repeated rows. DataCleaner.clean, the program's own code,
   finds each (member, date, item) in a dictionary: one look-up per row,
   O(n). Without the dictionary, each row would be compared with every
   record kept so far: O(n squared). The slow way below compares keys
   only and skips the checks DataCleaner also makes, so if anything it
   understates the difference.
2. Building the search tree. The program's balanced build
   (SearchTree.fill) sorts the counts and adds the middle one first:
   O(n log n), and the tree has the fewest levels possible. Inserting
   the counts one by one in item name order, as the program did before,
   is also O(n log n) on average but leaves a taller tree. Inserting
   them already sorted makes a straight line: O(n squared).
3. Finding a range of counts. The tree's range search (in_range) only
   opens a branch that can hold an answer: O(h + k) for a tree of h
   levels and k results. The old way walked every node in order and
   then kept those in the range: O(n). Both search a tree built with
   fill for the same 20 counts in the middle, so k stays the same as n
   grows.
4. Searching with and without indexes. The database has indexes on
   date and item, and SQLite makes one for the UNIQUE rule on member
   and date, which member searches use. With an index a search is
   O(log n); without one SQLite reads every row, O(n). The data is
   copied 1, 2, 4 and 8 times (see copied_records), so each search
   finds the same baskets at every size and only the work of finding
   them grows. Each size is searched as the program builds it, then
   with the two indexes dropped and member searches pointed at a plain
   table without the UNIQUE rule. SQLite's own account of each search
   (EXPLAIN QUERY PLAN) is printed, naming the index it used. (DROP
   INDEX and EXPLAIN QUERY PLAN are beyond the lecture materials and
   used only here; build log entry 208.)

This script is for the report only; the program does not use it.
"""

import os
import tempfile
import time
from contextlib import closing

import matplotlib.pyplot as plt

from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.input_validator import InputValidator
from basket_system.search_tree import SearchTree
from basket_system.settings import Settings


ROW_SIZES = [2000, 4000, 8000, 16000]
TREE_SIZES = [100, 200, 400, 800]
RANGE_SIZES = [1000, 2000, 4000, 8000]
RANGE_WIDTH = 20
REPEATS = 3
# A range search takes microseconds, so each time is for this many.
SEARCHES = 200
# Experiment 4: how many copies of the data, the searches made at each
# size, and what is searched for. Each copy moves the dates on by four
# years, so 29 February stays a real date.
COPIES = [1, 2, 4, 8]
DATABASE_SEARCHES = 1000
YEARS_PER_COPY = 4
MEMBERS_PER_COPY = 10000
SEARCH_MEMBER = 1808
SEARCH_DATE = "2015-07-21"
SEARCH_ITEM = "whole milk"
CHART = os.path.join("deliverables", "timing-chart.png")
# Everything printed is also saved here, so the results are kept.
RESULTS = os.path.join("deliverables", "timing-results.txt")
# The chart is drawn in the program's own colours (build log entries 148
# and 178): the program's way in blue, the slower way in amber.
PROGRAM_COLOUR = "#4D8DFF"
SLOWER_COLOUR = "#F5A524"
# A third line, where a chart compares three ways: grey.
OTHER_COLOUR = "#8B93A1"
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
    "legend.facecolor": "#1A1D24",
    "legend.edgecolor": "#262A33",
}


def average_time(job, value):
    """Return the average seconds job(value) takes, over REPEATS runs."""
    total = 0.0
    for _ in range(REPEATS):
        start = time.time()
        job(value)
        total = total + time.time() - start
    return total / REPEATS


def merge_by_comparing(keys):
    """Merge repeated keys by comparing each with every record so far."""
    records = []
    for key in keys:
        found = False
        for record in records:
            if record[0] == key:
                record[1] = record[1] + 1
                found = True
                break
        if not found:
            records.append([key, 1])
    return records


def build_tree(counts):
    """Insert each count into a new search tree, in the order given."""
    tree = SearchTree()
    for count in counts:
        tree.insert(count, "item " + str(count))
    return tree


def fill_tree(counts):
    """Build a new search tree from counts with the balanced build."""
    pairs = []
    for count in counts:
        pairs.append((count, "item " + str(count)))
    tree = SearchTree()
    tree.fill(pairs)
    return tree


def name_order(size):
    """Return 0 to size - 1 scrambled, as counts in item name order are.

    Multiplying by a prime and keeping the remainder visits every number
    once, in an order unrelated to its size.
    """
    counts = []
    for number in range(size):
        counts.append((number * 7919) % size)
    return counts


def walk_then_filter(tree, low, high):
    """The old way: walk every node, then keep those in the range."""
    kept = []
    for node in tree.in_order():
        if low <= node["count"] <= high:
            kept.append(node)
    return kept


def search_many_times(job):
    """Run job() SEARCHES times."""
    for _ in range(SEARCHES):
        job()


def copied_records(records, copies):
    """Return records copied copies times, each copy a separate store.

    The first copy is the records as they are. Each later copy has its
    own member numbers (MEMBERS_PER_COPY more each time), dates moved on
    by YEARS_PER_COPY years each time, and its own item names ("whole
    milk 2"). So a search for one member, one date or one item finds the
    same baskets however many copies there are. The records given are
    not changed.
    """
    copied = []
    for number in range(copies):
        for record in records:
            year = int(record["date"][:4]) + number * YEARS_PER_COPY
            item = record["item"]
            if number > 0:
                item = item + " " + str(number + 1)
            copied.append({
                "member_number": (record["member_number"]
                                  + number * MEMBERS_PER_COPY),
                "date": str(year) + record["date"][4:],
                "item": item,
                "quantity": record["quantity"],
            })
    return copied


def search_times(con, searches):
    """Return the seconds DATABASE_SEARCHES runs of each search take.

    searches is a list of (sql, value). Each time is averaged over
    REPEATS rounds.
    """
    times = []
    for sql, value in searches:
        times.append(average_time(run_one_search, [con, sql, value]))
    return times


def run_one_search(search):
    """Run one search DATABASE_SEARCHES times. search is [connection,
    sql, value]."""
    con, sql, value = search
    for _ in range(DATABASE_SEARCHES):
        con.execute(sql, (value,)).fetchone()


def query_plans(con, searches):
    """Return SQLite's own account of how it runs each search."""
    plans = []
    for sql, value in searches:
        rows = con.execute("EXPLAIN QUERY PLAN " + sql, (value,)).fetchall()
        plans.append(rows[-1][-1])
    return plans


def index_experiment(records):
    """Run experiment 4 and return (indexed, plain, plans).

    indexed and plain hold, for each size in COPIES, the times of the
    member, date and item searches; plans holds SQLite's account of the
    searches at the real size, with the indexes and without.
    """
    indexed = []
    plain = []
    plans = []
    for copies in COPIES:
        with tempfile.TemporaryDirectory() as folder:
            DatabaseManager.forget_instance()
            manager = DatabaseManager.get_instance(
                os.path.join(folder, "timing.db"))
            BasketRepository(manager).replace_all_baskets(
                copied_records(records, copies))
            with closing(manager.connect()) as con:
                item_id = con.execute("SELECT id FROM items WHERE name = ?",
                                      (SEARCH_ITEM,)).fetchone()[0]
                searches = [
                    ("SELECT COUNT(*) FROM transactions "
                     "WHERE member_number = ?", SEARCH_MEMBER),
                    ("SELECT COUNT(*) FROM transactions WHERE date = ?",
                     SEARCH_DATE),
                    ("SELECT COUNT(*) FROM basket_items WHERE item_id = ?",
                     item_id),
                ]
                indexed.append(search_times(con, searches))
                if copies == 1:
                    plans.append(query_plans(con, searches))

                # The same searches with no index to use. The UNIQUE
                # rule's index cannot be dropped on its own, so member
                # searches go to a plain table of the member numbers.
                with con:
                    con.execute('DROP INDEX "idx_transactions_date"')
                    con.execute('DROP INDEX "idx_basket_items_item_id"')
                    con.execute('CREATE TABLE "plain_members" '
                                '("member_number" INTEGER NOT NULL)')
                    con.executemany(
                        'INSERT INTO "plain_members" VALUES (?)',
                        con.execute("SELECT member_number FROM transactions"
                                    ).fetchall())
            searches[0] = ("SELECT COUNT(*) FROM plain_members "
                           "WHERE member_number = ?", SEARCH_MEMBER)
            # A new connection: the old one keeps its prepared searches,
            # and SQLite's account of them would still name the indexes.
            with closing(manager.connect()) as con:
                plain.append(search_times(con, searches))
                if copies == 1:
                    plans.append(query_plans(con, searches))
            DatabaseManager.forget_instance()
    return indexed, plain, plans


# What main has printed, line by line, for the results file.
said = []


def say(line=""):
    """Print line and keep it for the results file."""
    print(line)
    said.append(line)


def main():
    """Run the four experiments, print the times and save the chart."""
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    cleaner = DataCleaner(InputValidator(), settings.date_format)

    say("1. Merging repeated rows (seconds)")
    say("rows      dictionary   comparing")
    dictionary_times = []
    comparing_times = []
    for size in ROW_SIZES:
        part = rows[:size]
        keys = []
        for row in part:
            keys.append((row["member_number"], row["date"],
                         cleaner.tidy_item_name(row["item"])))
        dictionary_times.append(average_time(cleaner.clean, part))
        comparing_times.append(average_time(merge_by_comparing, keys))
        say(str(size).ljust(10) + ("%.4f" % dictionary_times[-1]).ljust(13)
              + "%.4f" % comparing_times[-1])

    say()
    say("2. Building the search tree (seconds)")
    say("counts    balanced     name order   sorted       levels")
    fill_times = []
    name_times = []
    sorted_times = []
    for size in TREE_SIZES:
        fill_times.append(average_time(fill_tree, name_order(size)))
        name_times.append(average_time(build_tree, name_order(size)))
        sorted_times.append(average_time(build_tree, list(range(size))))
        levels = (str(len(fill_tree(name_order(size)).levels())) + " / "
                  + str(len(build_tree(name_order(size)).levels())) + " / "
                  + str(size))
        say(str(size).ljust(10) + ("%.4f" % fill_times[-1]).ljust(13)
              + ("%.4f" % name_times[-1]).ljust(13)
              + ("%.4f" % sorted_times[-1]).ljust(13) + levels)

    say()
    say("3. Finding " + str(RANGE_WIDTH) + " counts in a range ("
          + str(SEARCHES) + " searches, seconds)")
    say("counts    range search walk then filter")
    search_times = []
    walk_times = []
    for size in RANGE_SIZES:
        tree = fill_tree(list(range(size)))
        low = size // 2
        high = low + RANGE_WIDTH - 1
        search_times.append(average_time(
            search_many_times, lambda: tree.in_range(low, high)))
        walk_times.append(average_time(
            search_many_times, lambda: walk_then_filter(tree, low, high)))
        say(str(size).ljust(10) + ("%.4f" % search_times[-1]).ljust(13)
              + "%.4f" % walk_times[-1])

    say()
    say("4. Searching with and without indexes ("
          + str(DATABASE_SEARCHES) + " searches each, seconds)")
    indexed, plain, plans = index_experiment(cleaner.clean(rows))
    say("copies    member       date         item         "
          "(with index / without)")
    for place in range(len(COPIES)):
        line = str(COPIES[place]).ljust(10)
        for search in range(3):
            line = line + ("%.3f/%.3f" % (indexed[place][search],
                                          plain[place][search])).ljust(13)
        say(line)
    names = ["member", "date", "item"]
    for search in range(3):
        say("  " + names[search] + " with index:    " + plans[0][search])
        say("  " + names[search] + " without index: " + plans[1][search])

    plt.rcParams.update(DARK_STYLE)
    figure, panels = plt.subplots(2, 2, figsize=(14, 9))
    left = panels[0][0]
    middle = panels[0][1]
    right = panels[1][0]
    bottom = panels[1][1]
    left.plot(ROW_SIZES, dictionary_times,
              label="Dictionary (DataCleaner): O(n)", color=PROGRAM_COLOUR)
    left.plot(ROW_SIZES, comparing_times,
              label="Comparing every record: O(n squared)",
              color=SLOWER_COLOUR)
    left.grid(True)
    left.set_title("Merging repeated rows")
    left.set_xlabel("Rows")
    left.set_ylabel("Seconds")
    left.legend()
    middle.plot(TREE_SIZES, fill_times,
                label="Balanced build (the program): O(n log n)",
                color=PROGRAM_COLOUR)
    middle.plot(TREE_SIZES, name_times,
                label="One by one in name order: O(n log n)",
                color=OTHER_COLOUR)
    middle.plot(TREE_SIZES, sorted_times,
                label="Sorted order, a straight line: O(n squared)",
                color=SLOWER_COLOUR)
    middle.grid(True)
    middle.set_title("Building the search tree")
    middle.set_xlabel("Different counts")
    middle.set_ylabel("Seconds")
    middle.legend()
    right.plot(RANGE_SIZES, search_times,
               label="Range search (the program): O(h + k)",
               color=PROGRAM_COLOUR)
    right.plot(RANGE_SIZES, walk_times,
               label="Walk every node, then filter: O(n)", color=SLOWER_COLOUR)
    right.grid(True)
    right.set_title("Finding " + str(RANGE_WIDTH) + " counts in a range")
    right.set_xlabel("Different counts")
    right.set_ylabel("Seconds for " + str(SEARCHES) + " searches")
    right.legend()
    styles = ["-", "--", ":"]
    for search in range(3):
        with_index = []
        without_index = []
        for place in range(len(COPIES)):
            with_index.append(indexed[place][search])
            without_index.append(plain[place][search])
        bottom.plot(COPIES, with_index, linestyle=styles[search],
                    color=PROGRAM_COLOUR,
                    label=names[search].capitalize() + ", with index")
        bottom.plot(COPIES, without_index, linestyle=styles[search],
                    color=SLOWER_COLOUR,
                    label=names[search].capitalize() + ", no index")
    bottom.grid(True)
    bottom.set_title("Searching with and without indexes: O(log n) "
                     "against O(n)")
    bottom.set_xlabel("Copies of the data")
    bottom.set_ylabel("Seconds for " + str(DATABASE_SEARCHES)
                      + " searches")
    bottom.legend()
    plt.tight_layout()
    # On a fresh copy of the project there is no deliverables folder.
    os.makedirs(os.path.dirname(CHART), exist_ok=True)
    plt.savefig(CHART, dpi=150)
    say()
    say("Chart saved: " + CHART)
    with open(RESULTS, "w", encoding="utf-8") as file:
        file.write("\n".join(said) + "\n")
    print("Results saved: " + RESULTS)


if __name__ == "__main__":
    main()

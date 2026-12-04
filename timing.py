"""Timing evidence for the report's Big-O claims.

Run from the Project folder with:  python timing.py

Three experiments, each at growing sizes, timed with time.time() as the
algorithms lecture shows, repeated and averaged. The times are printed
as a table and drawn as a chart, saved in the Report folder beside
Project, which is made if it is not there (plt.savefig is beyond the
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

This script is for the report only; the program does not use it.
"""

import os
import time

import matplotlib.pyplot as plt

from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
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
CHART = os.path.join("..", "Report", "timing-chart.png")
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


def main():
    """Run the three experiments, print the times and save the chart."""
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    cleaner = DataCleaner(InputValidator(), settings.date_format)

    print("1. Merging repeated rows (seconds)")
    print("rows      dictionary   comparing")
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
        print(str(size).ljust(10) + ("%.4f" % dictionary_times[-1]).ljust(13)
              + "%.4f" % comparing_times[-1])

    print()
    print("2. Building the search tree (seconds)")
    print("counts    balanced     name order   sorted       levels")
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
        print(str(size).ljust(10) + ("%.4f" % fill_times[-1]).ljust(13)
              + ("%.4f" % name_times[-1]).ljust(13)
              + ("%.4f" % sorted_times[-1]).ljust(13) + levels)

    print()
    print("3. Finding " + str(RANGE_WIDTH) + " counts in a range ("
          + str(SEARCHES) + " searches, seconds)")
    print("counts    range search walk then filter")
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
        print(str(size).ljust(10) + ("%.4f" % search_times[-1]).ljust(13)
              + "%.4f" % walk_times[-1])

    plt.rcParams.update(DARK_STYLE)
    figure, (left, middle, right) = plt.subplots(1, 3, figsize=(16, 4))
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
    plt.tight_layout()
    # On a fresh copy of the project there is no Report folder yet.
    os.makedirs(os.path.dirname(CHART), exist_ok=True)
    plt.savefig(CHART, dpi=150)
    print()
    print("Chart saved: " + CHART)


if __name__ == "__main__":
    main()

"""Timing evidence for the report's Big-O claims.

Run from the Project folder with:  python timing.py

Two experiments, each at growing sizes, timed with time.time() as the
algorithms lecture shows, repeated and averaged. The times are printed
as a table and drawn as a chart, saved in the Report folder beside
Project (plt.savefig is beyond the lecture materials; agreed as an
exception for this script, build log entry 132).

1. Merging repeated rows. DataCleaner.clean, the program's own code,
   finds each (member, date, item) in a dictionary: one look-up per row,
   O(n). Without the dictionary, each row would be compared with every
   record kept so far: O(n squared). The slow way below compares keys
   only and skips the checks DataCleaner also makes, so if anything it
   understates the difference.
2. Building the search tree. The program inserts the counts in item
   name order, which keeps the tree fairly balanced: O(n log n) on
   average. Inserting them already sorted makes a straight line: O(n
   squared). Sizes stop below 1,000 because the tree's insert calls
   itself once per level, and Python allows about 1,000 calls in a row.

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
REPEATS = 3
CHART = os.path.join("..", "Report", "timing-chart.png")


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


def name_order(size):
    """Return 0 to size - 1 scrambled, as counts in item name order are.

    Multiplying by a prime and keeping the remainder visits every number
    once, in an order unrelated to its size.
    """
    counts = []
    for number in range(size):
        counts.append((number * 7919) % size)
    return counts


def main():
    """Run both experiments, print the times and save the chart."""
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
    print("counts    name order   sorted")
    name_times = []
    sorted_times = []
    for size in TREE_SIZES:
        name_times.append(average_time(build_tree, name_order(size)))
        sorted_times.append(average_time(build_tree, list(range(size))))
        print(str(size).ljust(10) + ("%.4f" % name_times[-1]).ljust(13)
              + "%.4f" % sorted_times[-1])

    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4))
    left.plot(ROW_SIZES, dictionary_times,
              label="Dictionary (DataCleaner): O(n)")
    left.plot(ROW_SIZES, comparing_times,
              label="Comparing every record: O(n squared)")
    left.set_title("Merging repeated rows")
    left.set_xlabel("Rows")
    left.set_ylabel("Seconds")
    left.legend()
    right.plot(TREE_SIZES, name_times,
               label="Name order (the program): O(n log n)")
    right.plot(TREE_SIZES, sorted_times,
               label="Sorted order, a straight line: O(n squared)")
    right.set_title("Building the search tree")
    right.set_xlabel("Different counts")
    right.set_ylabel("Seconds")
    right.legend()
    plt.tight_layout()
    plt.savefig(CHART, dpi=150)
    print()
    print("Chart saved: " + CHART)


if __name__ == "__main__":
    main()

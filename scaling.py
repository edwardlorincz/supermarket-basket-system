"""Scaling evidence for the report: the whole program on more data.

Run from the Project folder with:  python scaling.py

timing.py measures single algorithms against slower ways of doing the
same job. This script asks a different question: how does each stage of
the program itself grow when there are 2, 5 and 10 times as many rows?
It is for the report's scalability discussion (section 9), so the
answer rests on measured numbers rather than guesses (build log entry
297).

The dataset is copied, as timing.py does (copied_records): each extra
copy has its own member numbers, its dates moved on four years and its
own item names ("whole milk 2"), so it adds new baskets and new items
instead of making the old baskets bigger. At 10 copies that is 387,650
rows, 149,630 baskets and 1,670 items.

The cleaner checks member numbers and dates against the real ranges, so
for the cleaning stage the copies keep the file's members and dates and
change only the item names. Every row is still cleaned and checked one
by one, which is what that stage's time depends on.

Seven stages are timed once at each size, with time.time() as the
algorithms lecture shows (each takes from a fraction of a second to
several seconds, so one run is enough to see the growth):

1. Clean: DataCleaner.clean on the raw rows.
2. Store: BasketRepository.replace_all_baskets, into a new database.
3. Read: BasketRepository.find_baskets, every basket.
4. SQL summary: StatisticsQueries.item_counts, a GROUP BY over every
   basket line.
5. Search tree: AlgorithmService.item_statistics (counts, tree build,
   in-order walk for the most and least purchased).
6. Item graph: AlgorithmService.links_overview (graph build, every pair's
   lift, most connected items).
7. Breadth-first search: AlgorithmService.item_links for whole milk.

The times are printed as a table with how many times longer each stage
took at 10 copies than at 1, then drawn as a chart; both are saved in
the deliverables folder (plt.savefig is agreed as an exception for the
timing scripts, build log entry 132). This script is for the report
only; the program does not use it.
"""

import os
import tempfile
import time

import matplotlib.pyplot as plt

from basket_system.algorithm_service import AlgorithmService
from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings
from basket_system.statistics_queries import StatisticsQueries
from timing import DARK_STYLE, copied_records


COPIES = [1, 2, 5, 10]
SEARCH_ITEM = "whole milk"
CHART = os.path.join("deliverables", "scaling-chart.png")
RESULTS = os.path.join("deliverables", "scaling-results.txt")
STAGES = ["Clean", "Store", "Read", "SQL summary", "Search tree",
          "Item graph", "Breadth-first search"]
# One colour for each stage, from the program's chart colours.
COLOURS = ["#4D8DFF", "#F5A524", "#8B93A1", "#3FB68B", "#E5484D",
           "#B07CFF", "#ECEDEF"]

# What main has printed, line by line, for the results file.
said = []


def say(line=""):
    """Print line and keep it for the results file."""
    print(line)
    said.append(line)


def copied_rows(rows, copies):
    """Return the raw rows copied copies times for the cleaning stage:
    the same members and dates, each later copy with its own item names
    ("whole milk 2") and line numbers, so no row is a repeat of
    another."""
    copied = []
    for number in range(copies):
        for row in rows:
            item = row["item"]
            if number > 0:
                item = item + " " + str(number + 1)
            copied.append({"line": row["line"] + number * len(rows),
                           "member_number": row["member_number"],
                           "date": row["date"], "item": item})
    return copied


def timed(job):
    """Return (seconds, result) for job()."""
    start = time.time()
    result = job()
    return time.time() - start, result


def run_size(rows, records, copies, settings):
    """Time the seven stages on copies copies of the data, and return
    (the seconds for each stage, the number of rows, baskets and items).
    """
    validator = InputValidator()
    cleaner = DataCleaner(validator, settings.date_format)
    times = []
    seconds, cleaned = timed(lambda: cleaner.clean(copied_rows(rows,
                                                                copies)))
    times.append(seconds)
    data = copied_records(records, copies)
    with tempfile.TemporaryDirectory() as folder:
        DatabaseManager.forget_instance()
        manager = DatabaseManager.get_instance(
            os.path.join(folder, "scaling.db"))
        repository = BasketRepository(manager)
        queries = StatisticsQueries(manager)
        service = AlgorithmService(repository, queries, validator, settings)
        everything = Filter()
        seconds, _ = timed(lambda: repository.replace_all_baskets(data))
        times.append(seconds)
        seconds, baskets = timed(lambda: repository.find_baskets(everything))
        times.append(seconds)
        seconds, items = timed(lambda: queries.item_counts(everything))
        times.append(seconds)
        seconds, _ = timed(lambda: service.item_statistics(everything, None,
                                                           None, 10))
        times.append(seconds)
        seconds, _ = timed(lambda: service.links_overview(everything))
        times.append(seconds)
        seconds, _ = timed(lambda: service.item_links(SEARCH_ITEM, 20))
        times.append(seconds)
        DatabaseManager.forget_instance()
    return times, (len(copied_rows(rows, copies)), len(baskets), len(items),
                   len(cleaned))


def main():
    """Time every stage at each size, print the table and save the
    chart and the results."""
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    records = DataCleaner(InputValidator(), settings.date_format).clean(rows)

    results = []
    for copies in COPIES:
        print("Timing " + str(copies) + " "
              + ("copy" if copies == 1 else "copies") + "...")
        results.append(run_size(rows, records, copies, settings))

    say("Scaling: each stage of the program on 1, 2, 5 and 10 copies of "
        "the dataset (seconds)")
    say()
    say("copies  rows      baskets   items  " + "".join(
        stage[:12].ljust(13) for stage in STAGES))
    for place in range(len(COPIES)):
        times, sizes = results[place]
        say(str(COPIES[place]).ljust(8) + str(sizes[0]).ljust(10)
            + str(sizes[1]).ljust(10) + str(sizes[2]).ljust(7)
            + "".join(("%.3f" % seconds).ljust(13) for seconds in times))
    say()
    say("How many times longer at 10 copies than at 1 (10 means it grew in "
        "step with the data):")
    first = results[0][0]
    last = results[-1][0]
    for number in range(len(STAGES)):
        growth = last[number] / first[number] if first[number] > 0 else 0
        say("  " + STAGES[number].ljust(22) + ("%.1f" % growth) + " times")

    plt.rcParams.update(DARK_STYLE)
    figure, axes = plt.subplots(figsize=(11, 6.5))
    for number in range(len(STAGES)):
        axes.plot(COPIES, [result[0][number] for result in results],
                  marker="o", color=COLOURS[number], label=STAGES[number])
    axes.grid(True)
    axes.set_title("Each stage of the program on more data")
    axes.set_xlabel("Copies of the dataset (1 copy = 38,765 rows)")
    axes.set_ylabel("Seconds")
    axes.set_xticks(COPIES)
    axes.legend()
    plt.tight_layout()
    os.makedirs(os.path.dirname(CHART), exist_ok=True)
    plt.savefig(CHART, dpi=150)
    say()
    say("Chart saved: " + CHART)
    with open(RESULTS, "w", encoding="utf-8") as file:
        file.write("\n".join(said) + "\n")
    print("Results saved: " + RESULTS)


if __name__ == "__main__":
    main()

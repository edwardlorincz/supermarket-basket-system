# Supermarket Basket Data Management and AI-Ready Analytics System

A Python program that loads a supermarket's basket dataset, cleans it,
stores it in an SQLite database, and lets an analyst explore it in the
browser: statistics, item links, SQL queries and exports.

## What you need

- **Python 3.9** (built and tested with Python 3.9.6). The pinned
  packages offer ready-made installs for Python 3.9 to 3.13; on a much
  newer Python, such as 3.15, matplotlib cannot install. If `python3` on
  your computer is newer, make the environment with a 3.9 to 3.13
  Python instead (for example `python3.9 -m venv .venv`).
- The packages in `requirements.txt` (installed below).

## Install

From the project folder (the one that holds `main.py`):

```bash
python3 -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

From the project folder, with the environment active:

```bash
streamlit run main.py
```

The browser opens on the **Overview** page. The first time the program
runs, it cleans `data/Supermarket_dataset_PAI.csv` and stores it in
`data/baskets.db`; later runs use the database as it is, even if
every basket has been deleted. A different
CSV file with the same three columns can be loaded once from the
Dataset page; it is cleaned in the same way, and "Reset to dataset
file" goes back to the file named in `settings.ini`.

## The pages

The pages are in the bar across the top. Overview stands on its own;
the **Analyse** menu holds the pages that only read, the **Manage data**
menu the pages that can change baskets, and the **Output** menu what
the system gives back.

| Page | Where | What it does |
|---|---|---|
| **Overview** | top bar | Five totals (records, basket lines, members, items, baskets), the key findings and two charts |
| **Statistics** | Analyse | Items, Members, Baskets and Activity, with filters and charts |
| **Item links** | Analyse | What is bought together: also bought, related items, common pairs and the most connected items, from the baskets that pass the filters |
| **SQL queries** | Analyse | Run your own SELECT queries (read only). **Find a query** picks one of six ready-made queries; **Build a query** writes one from a few choices (what to count, for each what, which baskets, the order and how many rows). A query must start with SELECT, so one starting with WITH is refused |
| **Records** | Manage data | Every basket, newest first, up to 100 rows at a time with Previous and Next: search by a member number or item, filter, and click a basket to update or delete it in the side panel. A switch shows the same records one line per item (read only), as they are stored |
| **Dataset** | Manage data | What cleaning the file found; reset the database to the file; or load a different CSV file once in its place (each asks first, at the top of the page) |
| **Export** | Output | The full report as Excel, with **Filters** to choose which of its 11 sections go in the file (one section alone can also be saved as CSV), or every basket in the two shapes AI tools read |
| **Activity log** | Output | Every change, download, query, load and reset, newest first, grouped by day: the last 7, 30 or 90 days or all time, one or more kinds, and a search. Click an entry to see it in full |

On Records, Statistics and Item links, the **Filters** button beside the
title opens the eight filters, and shows how many are applied, such as
"Filters (2)". Each applied filter appears as a chip under the title;
its cross takes that one filter away, and Clear all takes them all. The
three pages share the same filters. The Overview, the Export page and
the files for AI tools always use every basket.

The tables of baskets, statistics, item links, query results, key
findings and log entries each have a **Download CSV** button. Changes to
baskets, downloads, SQL queries, dataset loads and resets are written to
`logs/activity.log`, shown on the Activity log page.

## The two settings files

- **`settings.ini`**: where the dataset, database and log are; how dates
  are written in the dataset; how many rows lists start with; the rules
  for trusted and strong item links; and how many steps the search for
  related items takes. Each value has a comment.
- **`.streamlit/config.toml`**: how the program looks (colours, fonts, corners).

## How repeated rows are handled

The same member, date and item appears on more than one row 759 times.
Such a row could be one purchase entered twice, or the item bought
twice; the file has no quantity column and no time of day, so it cannot
say which. The program reads it as bought twice and keeps it as a
quantity on one basket line (38,765 rows become 38,006 basket lines
whose quantities add up to 38,765), because:

- a file with one row per item bought has no other way to show a second
  one;
- dropping the repeats would lose 759 rows for good, while a quantity
  loses nothing;
- nothing else depends on the choice: a basket holds each item once, so
  the number of baskets, the basket sizes and the item links are the
  same either way. Only the record count and the Quantity columns
  differ.

The Dataset page shows how many repeats were merged.

## The data structures and their cost

Both are written by hand in `basket_system/` (no library).

**The item graph (`ItemGraph`), with a breadth-first search.** Bought
together is a link between two items, and it works both ways, so the
items and their links are a graph: each item a node, each pair a link
weighted by the baskets that hold both. "Customers who bought this also
bought" is then the item's neighbours, and "related items" is a question
of what can be reached in a few steps, which is what a breadth-first
search answers, nearest first. It is on the Item links page.

**The search tree (`SearchTree`), with a range search.** The item lists
are ordered by how many baskets each item is in, and the page asks for a
range of counts (items in 100 to 200 baskets). A binary search tree
keeps the counts in order and can skip every branch outside the range,
where a plain list would be read from end to end. It is on the
Statistics page, under Items.

| What | Cost | Why |
| --- | --- | --- |
| Add one basket of k items to the graph | O(k squared) | every pair of its items gains 1; most baskets hold 2 or 3 items |
| Look up the weight of a link | O(1) | a dictionary of dictionaries |
| List the d items bought with an item | O(d) | its own dictionary is read once |
| Breadth-first search for related items | O(items + links) | each item joins the queue once and each link is looked at once from each end |
| Add one count to the tree | O(h), h levels | one path down from the top |
| Build the tree from n counts (`fill`) | O(n log n) | the counts are sorted once, then added middle first, which keeps h near log n |
| Walk every node in order | O(n) | each node is added to one list once |
| Range search giving k nodes | O(h + k) | at most two paths down, and each answer added once |

`python timing.py` measures the tree and the indexes (see Timing
evidence below), and `deliverables/structure-evidence.md` shows what
both structures give for the whole dataset.

## Tests

From the project folder:

```bash
python -m unittest
```

The whole run can take five to ten minutes. Most of that is
`tests/test_pages.py`, which opens every page with Streamlit's AppTest
and uses its main controls. For each of those tests Streamlit prints a
"missing ScriptRunContext" warning, which says itself that it can be
ignored; the run ends with `OK`.

To see how much of the code the tests reach, install `coverage`
(`pip install coverage`), then:

```bash
python -m coverage run --source=basket_system -m unittest
python -m coverage report
```

`--source=basket_system` measures the program's own classes. Without it
the report stops at a temporary file the page tests make. The last run
(11 December 2026) covered 95% of the program's statements, and 99% of
those outside the interface; the report is saved as
`deliverables/coverage-report.txt`.

## Timing evidence

`timing.py` measures four pieces of the program at growing sizes
(merging repeated rows, building the search tree, the tree's range
search, and database searches with and without their indexes). It saves
its chart as `deliverables/timing-chart.png` and everything it prints as
`deliverables/timing-results.txt`. It takes about a minute and a half:

```bash
python timing.py
```

## Scaling evidence

`scaling.py` times each stage of the program itself (cleaning, storing,
reading, an SQL summary, the search tree, the item graph and the
breadth-first search) on 1, 2, 5 and 10 copies of the dataset, up to
387,650 rows. It saves `deliverables/scaling-chart.png` and
`deliverables/scaling-results.txt`, and takes about a minute:

```bash
python scaling.py
```

## Recommender evidence

`recommender_test.py` tests whether the item links can predict what a
customer buys, before any recommender is built. It learns from the
baskets before 1 July 2015, hides one item at a time in the later
baskets, and counts how often each way of suggesting puts the hidden
item among up to five suggestions. It prints a table and saves a chart
as `deliverables/recommender-chart.png`:

```bash
python recommender_test.py
```

On the supplied dataset the best-selling items (24.6%) are not beaten
by suggestions based on what is in the basket (confidence 23.3%, lift
6.3%), so no recommender was added to the program.

## Deliverable files

`export_deliverables.py` makes the files the brief asks for, in the
`deliverables` folder, without touching the program's own database:

```bash
python export_deliverables.py
```

| File | Holds |
|---|---|
| `deliverables/schema.sql` | The four tables and two indexes, read back from a database the program has just made. Dates are stored as text written year first (SQLite has no date type), and a CHECK rule makes the database refuse any date that is not real |
| `deliverables/cleaned-baskets.csv` | The cleaned dataset: one row per basket line (basket code, member, date, item, quantity), 38,006 lines |
| `deliverables/sql-examples.md` | The six example queries from the SQL queries page, each with its output |
| `deliverables/full-report.xlsx` | The full report the Export page gives: eleven sheets of statistics and item links |
| `deliverables/baskets-for-ai-list.csv` | Every basket as one row with its items joined by `;`, the shape association rule mining reads (also on the Export page) |
| `deliverables/baskets-for-ai-table.csv` | Every basket as one row with a 0 or 1 for each of the 167 items, the shape machine-learning libraries read (also on the Export page) |
| `deliverables/structure-evidence.md` | What the search tree and the item graph give: the tree's shape, its rankings and a range search; the graph's size and the breadth-first search from whole milk; why each structure suits the baskets, and what each operation costs |
| `deliverables/charts/` | Four example charts of the whole dataset: the 10 most purchased items, baskets per month, basket sizes and the 10 most active members |

Each file is made through the same calls the pages make, and a test
checks that the saved files match what the script makes now.

## Folder layout

| Folder or file | Holds |
|---|---|
| `main.py` | Starts the program: makes the objects and starts the interface |
| `basket_system/` | One file per class or small family of classes: nineteen files for the data, database, analysis and router (the two that write SQL about baskets, `BasketRepository` and `StatisticsQueries`, share the `BasketStore` base class), and `pages/` with the eight page classes, their `Page` and `ScreenPart` bases, `FiltersBar` and `BasketForm` |
| `tests/` | One test file for each data, database and analysis class (`BasketStore` is tested with `StatisticsQueries`, and `Observer` through the classes that use it), `test_pages.py` for the router and every page, and one each for `timing.py`, `scaling.py`, `recommender_test.py` and `export_deliverables.py` |
| `data/` | The dataset CSV, and the database the program makes |
| `logs/` | The activity log, made the first time the program runs |
| `static/` | The font Bricolage Grotesque (with its licence; Fraunces and Space Grotesk from the first design are kept with theirs) and the logo, so the program needs no internet |
| `settings.ini`, `.streamlit/` | The two settings files |
| `requirements.txt` | The packages to install, with their versions |
| `timing.py` | The timing script |
| `scaling.py` | The scaling script: the whole program on more data |
| `recommender_test.py` | The recommender test script |
| `export_deliverables.py`, `deliverables/` | The script that makes the deliverable files, and those files (with the timing and recommender charts) |

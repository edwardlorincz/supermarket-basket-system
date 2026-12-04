"""Testing whether the item links can predict what a customer buys.

Run from the Project folder with:  python recommender_test.py

The report says the system's outputs are the starting point for a
recommender. This script tests that claim on the real data before any
recommender is built, in the way a model would be tested: learn from
earlier baskets, then check against later ones the rules never saw.

1. The baskets are split by date. The train baskets (before SPLIT_DATE)
   are the only ones counted. The test baskets (on or after it, with at
   least two items) are only used for checking.
2. For each test basket, each item in turn is hidden. A rule is given
   the items that are left and suggests up to SUGGESTIONS items. It is
   a hit if the hidden item is one of them.
3. Four ways of suggesting are compared:
   - most popular: the best-selling items, whatever is in the basket;
   - confidence: for each item in the basket, the share of its baskets
     that also held the candidate, added up;
   - lift: how many times more often than chance each basket item is
     bought with the candidate, added up (the measure the Item links
     page ranks by);
   - random: any items at all. This is worked out by arithmetic, not
     by drawing items, so the result is the same on every run.
4. A fifth figure shows why the split matters: the confidence rule
   again, but with the test baskets wrongly counted as well. It has
   more baskets to learn from, and among them are the very pairs it is
   then tested on, so it looks better than it is.

Three things to know when reading the figures:
- The pairs are counted with the program's own ItemGraph, and a link
  is trusted from the same number of baskets as in the program
  (link_minimum in settings.ini). So the confidence and lift rules
  sometimes have fewer than SUGGESTIONS items to suggest, or none,
  while the most popular rule always has enough.
- Candidates with the same score are put in name order, so which of
  them takes the last place is settled by the alphabet.
- The random figure takes every item to be in the train baskets, which
  is true of the supplied data.

The results are printed as a table and drawn as a bar chart, saved in
the Report folder beside Project, which is made if it is not there.
Horizontal bars (barh) are used in
the CUDA and GPU programming tutorial notebook; plt.savefig is beyond
the lecture materials, the same agreed exception as timing.py (build
log entry 132).

This script is for the report only; the program does not use it
(build log entries 193 and 194).
"""

import os

import matplotlib.pyplot as plt

from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.input_validator import InputValidator
from basket_system.item_graph import ItemGraph
from basket_system.settings import Settings


# Dates are written year first, so text compares in date order.
SPLIT_DATE = "2015-07-01"
SUGGESTIONS = 5
CHART = os.path.join("..", "Report", "recommender-chart.png")
# The same three colours as timing.py. Here: confidence and lift, the
# two measures on the Item links page, in blue; the result that
# wrongly counted the test baskets in amber; the two baselines in grey.
PROGRAM_COLOUR = "#4D8DFF"
WARNING_COLOUR = "#F5A524"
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
}


def baskets_from(records):
    """Return the baskets in records, each {"date", "items"}.

    records are DataCleaner's clean records. A basket is one member on
    one date, and its items are in the order the records give them.
    """
    baskets_by_key = {}
    baskets = []
    for record in records:
        key = str(record["member_number"]) + " " + record["date"]
        if key not in baskets_by_key:
            basket = {"date": record["date"], "items": []}
            baskets_by_key[key] = basket
            baskets.append(basket)
        baskets_by_key[key]["items"].append(record["item"])
    return baskets


def split_by_date(baskets, split_date):
    """Return (train, test): the baskets before split_date, and those
    on or after it that hold at least two items.

    A basket of one item cannot be tested, because hiding its item
    leaves nothing to suggest from.
    """
    train = []
    test = []
    for basket in baskets:
        if basket["date"] < split_date:
            train.append(basket)
        elif len(basket["items"]) >= 2:
            test.append(basket)
    return train, test


def count_items(baskets):
    """Return {item: how many of the baskets it is in}."""
    counts = {}
    for basket in baskets:
        for item in basket["items"]:
            counts[item] = counts.get(item, 0) + 1
    return counts


def build_graph(baskets):
    """Return the program's ItemGraph of the baskets."""
    graph = ItemGraph()
    for basket in baskets:
        graph.add_basket(basket["items"])
    return graph


def best_first(scores):
    """Return the items in scores, highest score first.

    Items with the same score are in name order. The names are sorted
    first; sorted() keeps items with equal keys in the order it found
    them, so sorting by score afterwards leaves ties in name order.
    """
    names = sorted(scores)
    return sorted(names, key=lambda name: scores[name], reverse=True)


def popular_scores(basket_items, counts):
    """Score every item not in the basket by how many baskets it is
    in. What is in the basket makes no other difference."""
    scores = {}
    for item in counts:
        if item not in basket_items:
            scores[item] = counts[item]
    return scores


def confidence_scores(basket_items, graph, counts, minimum):
    """Score each candidate by confidence, added up over the basket.

    For a basket item, the confidence of a candidate is the share of
    the basket item's baskets that also hold the candidate. Only links
    from at least minimum baskets are used.
    """
    scores = {}
    for item in basket_items:
        for candidate in graph.neighbours(item):
            together = graph.weight(item, candidate)
            if together >= minimum and candidate not in basket_items:
                scores[candidate] = (scores.get(candidate, 0)
                                     + together / counts[item])
    return scores


def lift_scores(basket_items, graph, counts, total, minimum):
    """Score each candidate by lift, added up over the basket.

    Lift is how many times more often than chance two items are bought
    together: the share of baskets holding both, divided by the two
    items' own shares multiplied. Only links from at least minimum
    baskets are used.
    """
    scores = {}
    for item in basket_items:
        for candidate in graph.neighbours(item):
            together = graph.weight(item, candidate)
            if together >= minimum and candidate not in basket_items:
                lift = (together * total
                        / (counts[item] * counts[candidate]))
                scores[candidate] = scores.get(candidate, 0) + lift
    return scores


def count_hits(test, score_basket, how_many):
    """Return (hits, trials) for one way of suggesting.

    Each item of each test basket is hidden in turn. score_basket is a
    function that takes the items that are left and returns
    {candidate: score}. It is a hit when the hidden item is among the
    how_many candidates with the highest scores.
    """
    hits = 0
    trials = 0
    for basket in test:
        for hidden in basket["items"]:
            left = []
            for item in basket["items"]:
                if item != hidden:
                    left.append(item)
            suggested = best_first(score_basket(left))[:how_many]
            if hidden in suggested:
                hits = hits + 1
            trials = trials + 1
    return hits, trials


def random_rate(test, item_total, how_many):
    """Return the share of hits that suggesting any items would give.

    With how_many suggestions drawn from the items not in the basket,
    the chance of a hit is how_many divided by how many items that is.
    The chances are averaged over every trial. item_total is how many
    different items there are; each is taken to be a candidate unless
    it is one of the items left in the basket.
    """
    chances = 0.0
    trials = 0
    for basket in test:
        candidates = item_total - (len(basket["items"]) - 1)
        for _ in basket["items"]:
            chances = chances + how_many / candidates
            trials = trials + 1
    if trials == 0:
        return 0.0
    return chances / trials


def measure(baskets, split_date, minimum, how_many):
    """Run the whole test and return its results as a dictionary.

    "train", "test" and "trials": how many baskets were learnt from,
    how many were checked, and how many items were hidden in all.
    "rows": five of {"rule", "hits", "rate"}: the four ways of
    suggesting, then the confidence rule with the test baskets wrongly
    counted. rate is hits divided by trials (0 if there were no
    trials), except for the random row: its rate comes from
    random_rate and its hits are None, because nothing is drawn.
    """
    train, test = split_by_date(baskets, split_date)
    counts = count_items(train)
    graph = build_graph(train)
    # The wrong way, for comparison: everything counted, test included.
    all_counts = count_items(baskets)
    all_graph = build_graph(baskets)

    popular = count_hits(
        test, lambda left: popular_scores(left, counts), how_many)
    confidence = count_hits(
        test,
        lambda left: confidence_scores(left, graph, counts, minimum),
        how_many)
    lift = count_hits(
        test,
        lambda left: lift_scores(left, graph, counts, len(train), minimum),
        how_many)
    leaked = count_hits(
        test,
        lambda left: confidence_scores(left, all_graph, all_counts,
                                       minimum),
        how_many)

    trials = popular[1]
    rows = [
        {"rule": "Most popular items", "hits": popular[0]},
        {"rule": "Confidence, added up", "hits": confidence[0]},
        {"rule": "Lift, added up", "hits": lift[0]},
        {"rule": "Any items (random)", "hits": None},
        {"rule": "Confidence, test baskets wrongly counted",
         "hits": leaked[0]},
    ]
    for row in rows:
        if row["hits"] is None:
            row["rate"] = random_rate(test, len(counts), how_many)
        elif trials > 0:
            row["rate"] = row["hits"] / trials
        else:
            row["rate"] = 0.0
    return {"train": len(train), "test": len(test), "trials": trials,
            "rows": rows}


def draw_chart(result, path):
    """Save the results as a horizontal bar chart at path.

    The folder in path is made if it is not there, as it is not on a
    fresh copy of the project.
    """
    names = []
    rates = []
    colours = []
    for row in result["rows"]:
        names.append(row["rule"])
        rates.append(row["rate"] * 100)
        if row["rule"].startswith("Confidence, test"):
            colours.append(WARNING_COLOUR)
        elif row["rule"].startswith("Most") or row["rule"].startswith("Any"):
            colours.append(OTHER_COLOUR)
        else:
            colours.append(PROGRAM_COLOUR)
    # The first rule is drawn at the top.
    names.reverse()
    rates.reverse()
    colours.reverse()

    plt.rcParams.update(DARK_STYLE)
    figure, axes = plt.subplots(figsize=(10, 4))
    axes.barh(names, rates, color=colours)
    for place in range(len(rates)):
        axes.text(rates[place] + 0.3, place, "%.1f%%" % rates[place],
                  va="center")
    axes.set_xlim(0, 30)
    axes.grid(True, axis="x")
    axes.set_axisbelow(True)
    axes.set_title("Hidden item among the " + str(SUGGESTIONS)
                   + " suggestions (" + format(result["trials"], ",")
                   + " trials)")
    axes.set_xlabel("Hits (%)")
    plt.tight_layout()
    folder = os.path.dirname(path)
    if folder != "":
        os.makedirs(folder, exist_ok=True)
    plt.savefig(path, dpi=150)


def main():
    """Load the dataset, run the test, print the table and save the
    chart."""
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    cleaner = DataCleaner(InputValidator(), settings.date_format)
    baskets = baskets_from(cleaner.clean(rows))
    result = measure(baskets, SPLIT_DATE, settings.link_minimum,
                     SUGGESTIONS)

    print("Train baskets (before " + SPLIT_DATE + "): "
          + str(result["train"]))
    print("Test baskets (two or more items): " + str(result["test"]))
    print("Trials (one hidden item each): " + str(result["trials"]))
    print()
    print("Rule".ljust(44) + "Hits".ljust(8) + "Rate")
    for row in result["rows"]:
        hits = "-"
        if row["hits"] is not None:
            hits = str(row["hits"])
        print(row["rule"].ljust(44) + hits.ljust(8)
              + "%.1f%%" % (row["rate"] * 100))

    draw_chart(result, CHART)
    print()
    print("Chart saved: " + CHART)


if __name__ == "__main__":
    main()

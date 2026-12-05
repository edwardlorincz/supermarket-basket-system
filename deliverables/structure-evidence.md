# Evidence of the data structures and the algorithm

What the program's search tree and item graph give for the whole cleaned dataset. Made by `export_deliverables.py` through the same calls the Statistics and Item links pages make (`AlgorithmService.item_statistics` and `item_links`).

## 1. The search tree (`SearchTree`)

A binary search tree of the items, ordered by how many baskets each is in. Items in the same number of baskets share a node.

| Fact | Value |
| --- | --- |
| Items | 167 |
| Nodes (different counts) | 132 |
| Levels in this tree | 8 |
| Fewest levels possible | 8 |
| Levels if the counts were added in sorted order | 132 |

The top of the tree, level by level:

| Level | Counts |
| --- | --- |
| 1 | 129 |
| 2 | 44, 326 |
| 3 | 20, 74, 216, 582 |

Most purchased (the in-order walk, read from its end):

| Item | Baskets | Share of baskets |
| --- | --- | --- |
| whole milk | 2,363 | 15.8% |
| other vegetables | 1,827 | 12.2% |
| rolls/buns | 1,646 | 11.0% |
| soda | 1,453 | 9.7% |
| yogurt | 1,285 | 8.6% |

Least purchased (the in-order walk, read from its start):

| Item | Baskets | Share of baskets |
| --- | --- | --- |
| kitchen utensil | 1 | under 0.1% |
| preservation products | 1 | under 0.1% |
| baby cosmetics | 3 | under 0.1% |
| bags | 4 | under 0.1% |
| frozen chicken | 5 | under 0.1% |

Range search: items in 500 to 1,000 baskets. The search opens only the branches that can hold such a count. It finds 18 of the 167 items; the most purchased of them:

| Item | Baskets | Share of baskets |
| --- | --- | --- |
| bottled water | 908 | 6.1% |
| sausage | 903 | 6.0% |
| citrus fruit | 795 | 5.3% |
| pastry | 774 | 5.2% |
| pip fruit | 734 | 4.9% |

## 2. The item graph (`ItemGraph`) and the breadth-first search

Each item is a node. Two items are joined when a basket holds both, and the weight of the link is how many baskets do.

| Fact | Value |
| --- | --- |
| Items (nodes) | 167 |
| Pairs bought together at least once (links) | 6,260 |
| Strong links (the ones the search follows) | 145 |
| Items bought with whole milk at least once | 155 |

Bought with whole milk more often than chance (highest lift first):

| Item | Baskets together | Lift |
| --- | --- | --- |
| brandy | 13 | 2.17 |
| softener | 12 | 1.85 |
| canned fruit | 6 | 1.81 |
| syrup | 6 | 1.81 |
| artif. sweetener | 8 | 1.75 |

Breadth-first search from whole milk over the strong links. Step 1 items are linked to whole milk itself; step 2 items are linked to a step 1 item.

| Item | Step | Reached through | Lift of that link |
| --- | --- | --- | --- |
| brandy | 1 | whole milk | 2.17 |
| softener | 1 | whole milk | 1.85 |
| canned fruit | 1 | whole milk | 1.81 |
| syrup | 1 | whole milk | 1.81 |
| artif. sweetener | 1 | whole milk | 1.75 |
| house keeping products | 1 | whole milk | 1.55 |
| light bulbs | 1 | whole milk | 1.53 |
| soda | 2 | softener | 1.51 |
| sausage | 2 | house keeping products | 1.84 |

The most connected items: those with the most strong links. Counted over every link instead, the best-sellers would simply come first.

| Item | Strong links | Linked to at all | Baskets |
| --- | --- | --- | --- |
| sausage | 9 | 145 | 903 |
| frankfurter | 8 | 132 | 565 |
| canned beer | 7 | 142 | 702 |
| whole milk | 7 | 155 | 2,363 |
| condensed milk | 6 | 80 | 98 |

## 3. Why these structures, and what they cost

**The graph.** Bought together is a link between two items, and it works both ways, so the items and their links are a graph: each item a node, each pair a link weighted by the baskets that hold both. "Customers who bought this also bought" is then the item's neighbours, and "related items" is a question of what can be reached in a few steps, which is what a breadth-first search answers, nearest first.

**The tree.** The item lists are ordered by how many baskets each item is in, and the page asks for a range of counts (items in 100 to 200 baskets). A binary search tree keeps the counts in order and can skip every branch outside the range, where a plain list would be read from end to end.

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

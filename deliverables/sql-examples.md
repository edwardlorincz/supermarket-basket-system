# Example SQL queries and their outputs

These are the example queries on the program's SQL queries page, run on the whole cleaned dataset. Made by `export_deliverables.py` through the same call the page makes, so each output is what the program shows.

## 1. Most purchased items

```sql
SELECT items.name, COUNT(*) AS baskets
FROM basket_items
INNER JOIN items ON items.id = basket_items.item_id
GROUP BY items.name
ORDER BY baskets DESC
LIMIT 10
```

| name | baskets |
| --- | --- |
| whole milk | 2363 |
| other vegetables | 1827 |
| rolls/buns | 1646 |
| soda | 1453 |
| yogurt | 1285 |
| root vegetables | 1041 |
| tropical fruit | 1014 |
| bottled water | 908 |
| sausage | 903 |
| citrus fruit | 795 |

10 rows.

## 2. Most active members

```sql
SELECT member_number, COUNT(*) AS baskets
FROM transactions
GROUP BY member_number
ORDER BY baskets DESC, member_number
LIMIT 10
```

| member_number | baskets |
| --- | --- |
| 1379 | 11 |
| 2193 | 11 |
| 2271 | 11 |
| 3737 | 11 |
| 4338 | 11 |
| 1052 | 10 |
| 1275 | 10 |
| 1410 | 10 |
| 1574 | 10 |
| 1793 | 10 |

10 rows.

## 3. Baskets on each day

```sql
SELECT date, COUNT(*) AS baskets
FROM transactions
GROUP BY date
ORDER BY date
```

| date | baskets |
| --- | --- |
| 2014-01-01 | 21 |
| 2014-01-02 | 25 |
| 2014-01-03 | 21 |
| 2014-01-04 | 17 |
| 2014-01-05 | 24 |
| 2014-01-06 | 23 |
| 2014-01-07 | 27 |
| 2014-01-08 | 22 |
| 2014-01-09 | 21 |
| 2014-01-10 | 12 |
| 2014-01-11 | 26 |

The first 11 of 728 rows.

## 4. One member's baskets

```sql
SELECT transactions.date, items.name, basket_items.quantity
FROM transactions
INNER JOIN basket_items
    ON basket_items.transaction_id = transactions.id
INNER JOIN items ON items.id = basket_items.item_id
WHERE transactions.member_number = 1808
ORDER BY transactions.date, items.name
```

| date | name | quantity |
| --- | --- | --- |
| 2014-11-29 | meat | 1 |
| 2014-11-29 | whole milk | 1 |
| 2014-12-15 | citrus fruit | 1 |
| 2014-12-15 | napkins | 1 |
| 2014-12-15 | sugar | 1 |
| 2015-02-04 | long life bakery product | 1 |
| 2015-02-04 | semi-finished bread | 1 |
| 2015-07-21 | candy | 1 |
| 2015-07-21 | rolls/buns | 1 |
| 2015-07-21 | tropical fruit | 1 |

10 rows.

## 5. Items bought with whole milk

```sql
SELECT items.name, COUNT(*) AS baskets
FROM (SELECT basket_items.transaction_id
      FROM basket_items
      INNER JOIN items ON items.id = basket_items.item_id
      WHERE items.name = 'whole milk') AS milk
INNER JOIN basket_items
    ON basket_items.transaction_id = milk.transaction_id
INNER JOIN items ON items.id = basket_items.item_id
GROUP BY items.name
-- whole milk itself comes first, in all of its baskets
ORDER BY baskets DESC
LIMIT 11
```

| name | baskets |
| --- | --- |
| whole milk | 2363 |
| other vegetables | 222 |
| rolls/buns | 209 |
| soda | 174 |
| yogurt | 167 |
| sausage | 134 |
| tropical fruit | 123 |
| root vegetables | 113 |
| citrus fruit | 107 |
| bottled water | 107 |
| bottled beer | 107 |

11 rows.

## 6. Average basket size

```sql
SELECT AVG(lines) AS average_items
FROM (SELECT transaction_id, COUNT(*) AS lines
      FROM basket_items
      GROUP BY transaction_id) AS sizes
```

| average_items |
| --- |
| 2.539998663369645 |

1 row.

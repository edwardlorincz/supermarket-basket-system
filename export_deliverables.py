"""Makes two of the files the brief asks to be submitted.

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

Everything is done in a temporary database, so the program's own
database is never touched. Like timing.py, this script is for the
submission only; the program does not use it (build log entry 177).
"""

import os
import tempfile

import pandas as pd

from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import DatabaseManager
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.settings import Settings


FOLDER = "deliverables"
SCHEMA_FILE = os.path.join(FOLDER, "schema.sql")
BASKETS_FILE = os.path.join(FOLDER, "cleaned-baskets.csv")
SCHEMA_HEADING = (
    "-- The database schema of the Supermarket Basket Data Management and\n"
    "-- AI-Ready Analytics System (SQLite): four tables and two indexes.\n"
    "-- Made by export_deliverables.py from a database the program had\n"
    "-- just created, so it matches the program exactly.\n"
)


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


def main():
    """Load, clean and store the dataset, then write both files."""
    settings = Settings("settings.ini")
    rows = DataLoader(settings.dataset_path).load()
    cleaner = DataCleaner(InputValidator(), settings.date_format)
    records = cleaner.clean(rows)

    with tempfile.TemporaryDirectory() as folder:
        DatabaseManager._instance = None
        manager = DatabaseManager.get_instance(
            os.path.join(folder, "deliverables.db")
        )
        repository = BasketRepository(manager)
        repository.replace_all_baskets(records)
        statements = manager.schema()
        baskets = repository.find_baskets(Filter())
        DatabaseManager._instance = None

    lines = basket_lines(baskets)
    os.makedirs(FOLDER, exist_ok=True)
    with open(SCHEMA_FILE, "w", encoding="utf-8") as file:
        file.write(schema_text(statements))
    pd.DataFrame(lines).to_csv(BASKETS_FILE, index=False)

    quantities = 0
    for line in lines:
        quantities = quantities + line["quantity"]
    print("Schema saved: " + SCHEMA_FILE + " (" + str(len(statements))
          + " statements)")
    print("Cleaned dataset saved: " + BASKETS_FILE)
    print("  " + str(len(lines)) + " basket lines in " + str(len(baskets))
          + " baskets; quantities add up to " + str(quantities)
          + ", the rows in the dataset file (" + str(cleaner.rows_received)
          + ")")


if __name__ == "__main__":
    main()

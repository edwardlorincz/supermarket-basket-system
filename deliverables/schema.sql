-- The database schema of the Supermarket Basket Data Management and
-- AI-Ready Analytics System (SQLite): four tables and two indexes.
-- Made by export_deliverables.py from a database the program had
-- just created, so it matches the program exactly.

CREATE TABLE "members" (
            "member_number" INTEGER NOT NULL,
            PRIMARY KEY("member_number")
        );

CREATE TABLE "items" (
            "id"   INTEGER NOT NULL,
            "name" TEXT NOT NULL UNIQUE CHECK("name" <> ''),
            PRIMARY KEY("id" AUTOINCREMENT)
        );

CREATE TABLE "transactions" (
            "id"            INTEGER NOT NULL,
            "basket_code"   TEXT NOT NULL UNIQUE,
            "member_number" INTEGER NOT NULL,
            "date"          TEXT NOT NULL CHECK("date" IS date("date")),
            PRIMARY KEY("id" AUTOINCREMENT),
            UNIQUE("member_number", "date"),
            FOREIGN KEY("member_number") REFERENCES "members"("member_number")
        );

CREATE TABLE "basket_items" (
            "transaction_id" INTEGER NOT NULL,
            "item_id"        INTEGER NOT NULL,
            "quantity"       INTEGER NOT NULL CHECK("quantity" > 0),
            PRIMARY KEY("transaction_id", "item_id"),
            FOREIGN KEY("transaction_id") REFERENCES "transactions"("id"),
            FOREIGN KEY("item_id") REFERENCES "items"("id")
        );

CREATE INDEX "idx_transactions_date"
        ON "transactions"("date");

CREATE INDEX "idx_basket_items_item_id"
        ON "basket_items"("item_id");

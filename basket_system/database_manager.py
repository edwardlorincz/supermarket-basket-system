"""Looking after the database file.

The DatabaseManager class is the one place that knows where the SQLite
database is. It creates the four tables and hands out connections to
them. It is a Singleton: the program only ever has one manager.

It does not keep a connection open. Each piece of work asks for a
connection, uses it and closes it:

    with closing(manager.connect()) as con:
        with con:
            con.execute(...)
"""

import os
import sqlite3
from contextlib import closing


class DatabaseManagerError(Exception):
    """Raised when the database cannot be set up or opened."""


class DatabaseManager:
    """Knows where the database is, creates its tables and opens connections.

    It cannot be created directly: DatabaseManager(path) raises
    DatabaseManagerError. Ask for it with DatabaseManager.get_instance(),
    which always gives the same manager.
    """

    # The one manager, once it has been created.
    _instance = None
    # True only while get_instance() is creating the manager, so the
    # constructor can refuse to be called from anywhere else.
    _creating = False

    # One customer.
    CREATE_MEMBERS = """
        CREATE TABLE IF NOT EXISTS "members" (
            "member_number" INTEGER NOT NULL,
            PRIMARY KEY("member_number")
        )
    """

    # One product. Its name is stored once, here.
    CREATE_ITEMS = """
        CREATE TABLE IF NOT EXISTS "items" (
            "id"   INTEGER NOT NULL,
            "name" TEXT NOT NULL UNIQUE CHECK("name" <> ''),
            PRIMARY KEY("id" AUTOINCREMENT)
        )
    """

    # One basket: one member on one date.
    # SQLite has no date type, so a date is text written year first
    # (2015-07-21), which sorts and compares in date order. The CHECK
    # makes the database itself refuse anything that is not a real
    # date in that form: date() gives the same text back for a real
    # date, a different one for an impossible day such as 2015-02-30,
    # and nothing for anything else. IS, not =, so that "nothing" is a
    # refusal and not let through. InputValidator checks every date
    # first; this is the second lock. (date() is beyond the lecture
    # materials; build log entry 206.)
    CREATE_TRANSACTIONS = """
        CREATE TABLE IF NOT EXISTS "transactions" (
            "id"            INTEGER NOT NULL,
            "basket_code"   TEXT NOT NULL UNIQUE,
            "member_number" INTEGER NOT NULL,
            "date"          TEXT NOT NULL CHECK("date" IS date("date")),
            PRIMARY KEY("id" AUTOINCREMENT),
            UNIQUE("member_number", "date"),
            FOREIGN KEY("member_number") REFERENCES "members"("member_number")
        )
    """

    # One product in one basket, and how many of it.
    CREATE_BASKET_ITEMS = """
        CREATE TABLE IF NOT EXISTS "basket_items" (
            "transaction_id" INTEGER NOT NULL,
            "item_id"        INTEGER NOT NULL,
            "quantity"       INTEGER NOT NULL CHECK("quantity" > 0),
            PRIMARY KEY("transaction_id", "item_id"),
            FOREIGN KEY("transaction_id") REFERENCES "transactions"("id"),
            FOREIGN KEY("item_id") REFERENCES "items"("id")
        )
    """

    # Indexes make looking baskets up by date or item quicker. Looking up
    # by member already has one: SQLite makes it for the UNIQUE rule on
    # member number and date.
    CREATE_INDEXES = [
        """
        CREATE INDEX IF NOT EXISTS "idx_transactions_date"
        ON "transactions"("date")
        """,
        """
        CREATE INDEX IF NOT EXISTS "idx_basket_items_item_id"
        ON "basket_items"("item_id")
        """,
    ]

    @staticmethod
    def get_instance(database_path=None):
        """Return the one DatabaseManager, creating it on the first call.

        database_path is where the database file is (or will be made).
        It must be given on the first call. Later calls can leave it
        out; giving a different path is an error, because the program
        has one database.
        """
        if DatabaseManager._instance is None:
            if database_path is None:
                raise DatabaseManagerError(
                    "The database location must be given the first time "
                    "the database manager is asked for"
                )
            DatabaseManager._creating = True
            try:
                DatabaseManager._instance = DatabaseManager(database_path)
            finally:
                DatabaseManager._creating = False
        elif database_path is not None:
            current_path = DatabaseManager._instance.database_path
            if os.path.abspath(database_path) != current_path:
                raise DatabaseManagerError(
                    "The database manager already uses " + current_path
                    + " and cannot be changed to " + database_path
                )
        return DatabaseManager._instance

    @staticmethod
    def forget_instance():
        """Let go of the one manager, so the next get_instance() makes a
        new one, perhaps for another database.

        The program never does this. The tests do, so each gets its own
        temporary database, and so do the scripts that work in one.
        """
        DatabaseManager._instance = None

    def __init__(self, database_path):
        """Remember where the database is and make sure its tables exist.

        Only get_instance() may call this; called from anywhere else it
        raises DatabaseManagerError, so the program can never hold a
        second manager (the Singleton pattern).
        """
        if not DatabaseManager._creating:
            raise DatabaseManagerError(
                "The database manager cannot be created directly; ask "
                "for it with DatabaseManager.get_instance()"
            )
        self._database_path = os.path.abspath(database_path)
        self._make_folder()
        self.create_tables()

    def _make_folder(self):
        """Create the folder the database file lives in, if it is missing."""
        folder = os.path.dirname(self._database_path)
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            raise DatabaseManagerError(
                "The folder for the database could not be created: " + folder
            )

    def connect(self):
        """Open and return a new connection to the database.

        Foreign keys are switched on, so the database refuses a link to
        a member, basket or item that does not exist. SQLite leaves this
        check off unless each connection asks for it.

        The caller closes the connection, normally with closing():

            with closing(manager.connect()) as con:
        """
        # If the file has gone since the program started (deleted while
        # it runs, even with its folder), it is made again with its
        # tables, so the pages show an empty database rather than an
        # error until a restart.
        new_file = not os.path.exists(self._database_path)
        if new_file:
            self._make_folder()
        try:
            con = sqlite3.connect(self._database_path)
        except sqlite3.Error:
            raise DatabaseManagerError(
                "The database could not be opened: " + self._database_path
            )
        try:
            con.execute("PRAGMA foreign_keys = ON")
            if new_file:
                self._create_on(con)
        except sqlite3.Error:
            con.close()
            raise DatabaseManagerError(
                "The database could not be opened: " + self._database_path
            )
        return con

    def create_tables(self):
        """Create the four tables and two indexes if they do not exist.

        Doing this again changes nothing and loses no data. If it is
        ever stopped part of the way through, running it again creates
        whatever is still missing.
        """
        try:
            with closing(self.connect()) as con:
                self._create_on(con)
        except sqlite3.Error:
            raise DatabaseManagerError(
                "The database tables could not be created in "
                + self._database_path
            )

    def _create_on(self, con):
        """Run the four CREATE TABLE and two CREATE INDEX statements on
        con. Each is IF NOT EXISTS, so running them again changes
        nothing."""
        statements = [
            self.CREATE_MEMBERS,
            self.CREATE_ITEMS,
            self.CREATE_TRANSACTIONS,
            self.CREATE_BASKET_ITEMS,
        ] + self.CREATE_INDEXES
        # SQLite saves each CREATE statement as soon as it runs.
        for statement in statements:
            con.execute(statement)

    def schema(self):
        """Return the statements that made the tables and indexes.

        They are read back from the database itself (its sqlite_master
        table), in the order they were made, so a copy written to a
        file cannot differ from what the program really uses. SQLite's
        own tables and its automatic indexes are left out.

        Raises DatabaseManagerError if the database cannot be read.
        """
        try:
            with closing(self.connect()) as con:
                rows = con.execute(
                    "SELECT sql FROM sqlite_master "
                    "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
                    "ORDER BY rowid"
                ).fetchall()
        except sqlite3.Error:
            raise DatabaseManagerError(
                "The database schema could not be read from "
                + self._database_path
            )
        statements = []
        for row in rows:
            statements.append(row[0])
        return statements

    @property
    def database_path(self):
        """The full path of the database file."""
        return self._database_path

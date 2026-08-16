# ============================================================================
# THE DARKO METHOD 2026: Shared Data Access Layer
# ============================================================================
# WHAT THIS FILE IS
#   One class, `Database`, that wraps every conversation with the database.
#   Every data module in this program goes through it, so the whole curriculum
#   reads and writes data the same way.
#
# WHY A CLASS, NOT LOOSE FUNCTIONS
#   A class lets us hold related state together (the connection, which schema we
#   read from, which schema we write to) and expose clean methods that use that
#   state. It also lets us pass in a different database for testing without
#   changing any calling code. That technique is called dependency injection,
#   and you will see it in the constructor below.
#
# WHAT IT GIVES YOU
#   read_source(table)        -> read a source table into a DataFrame (read-only)
#   read_sql(query)           -> run any SELECT and get a DataFrame
#   write_own(df, table)      -> write a DataFrame into YOUR schema
#   log_run(...)              -> append an audit row to YOUR etl_runs table
#   ensure_own_schema()       -> create your schema if it does not exist yet
#
# THE SAFETY MODEL (read this twice)
#   You READ from the source schema. You WRITE only into your own schema.
#   The source data is shared and read-only. Nothing here ever writes to it.
# ============================================================================

from __future__ import annotations          # lets us write modern type hints freely

import pandas as pd                          # DataFrames: the table-in-memory we pass around
from sqlalchemy import text                  # text() wraps raw SQL safely for SQLAlchemy
from sqlalchemy.engine import Engine         # the type of the connection object (for hints)

__all__ = ["Database", "db"]

import config                                # the shared engine, INDUSTRY, LEARNER_SCHEMA, logger


class Database:
    """A thin, safe wrapper around the project database.

    You normally do not create one yourself. The module-level `db` instance at
    the bottom of this file is ready to use:

        from darko_data import db
        sales = db.read_source("sales")
    """

    # ---- Construction -------------------------------------------------------
    def __init__(
        self,
        engine: Engine | None = None,        # the live connection; defaults to config's
        source_schema: str | None = None,    # the read-only schema we read FROM
        own_schema: str | None = None,       # the schema we write our work INTO
        logger=None,                         # where to send log messages
    ) -> None:
        # `x or y` means "use x if it is set, otherwise fall back to y". This is
        # the dependency-injection seam: tests can pass a fake engine/schema,
        # while normal use falls back to the shared config values.
        self.engine = engine or config.engine
        self.source_schema = source_schema or config.INDUSTRY
        self.own_schema = own_schema or config.LEARNER_SCHEMA
        self.log = logger or config.logger

    # ---- Reading (from the read-only source) --------------------------------
    def read_source(self, table: str, limit: int | None = None) -> pd.DataFrame:
        """Read a whole table from the source schema into a DataFrame.

        Why fully-qualify with the schema name: the database holds many schemas
        (one per industry, plus every learner's). Naming the schema makes sure
        we read the right table and not a same-named one elsewhere.
        """
        # Double-quote the identifiers so mixed-case or reserved names still work.
        sql = f'SELECT * FROM "{self.source_schema}"."{table}"'
        if limit is not None:                      # optional cap, handy for a quick peek
            sql += f" LIMIT {int(limit)}"          # int() guards against anything non-numeric
        # `with ... as conn` opens a connection and guarantees it is closed after,
        # even if an error happens. That is the standard safe pattern.
        with self.engine.connect() as conn:
            df = pd.read_sql(text(sql), conn)      # run the query, get a DataFrame back
        self.log.info(f"Read {len(df)} rows from {self.source_schema}.{table}")
        return df

    def read_sql(self, query: str) -> pd.DataFrame:
        """Run any SELECT you write and get a DataFrame back.

        Use this when you want the database to do the heavy work (filtering,
        joining, aggregating) before the result ever reaches pandas, which is
        far faster than pulling whole tables and doing it in Python.
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn)

    # ---- Writing (into your own schema only) --------------------------------
    def ensure_own_schema(self) -> None:
        """Make sure your own schema exists before writing to it.

        Cohort learners already have their assigned schema, so this finds it and
        returns without doing anything. Self-serve learners get the schema
        created on first use. We check first so we never need create-permission
        we might not have.
        """
        with self.engine.connect() as conn:
            # Parameterised query (:s) so the schema name is passed as data, not
            # glued into the SQL string. This is the habit that prevents SQL
            # injection; build it in even when the value comes from your config.
            found = conn.execute(
                text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
                {"s": self.own_schema},
            ).fetchone()
        if found:                                  # it already exists -> nothing to do
            return
        try:
            # `engine.begin()` opens a transaction and commits it on success.
            with self.engine.begin() as conn:
                conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{self.own_schema}"'))
            self.log.info(f"Created schema {self.own_schema}.")
        except Exception as exc:
            # Fail with a message that tells the learner exactly how to fix it,
            # instead of a raw database error they cannot interpret.
            self.log.error(
                f"Could not create schema '{self.own_schema}': {exc}\n"
                "Cohort learners: set LEARNER_SCHEMA in config.py to the schema "
                "you were assigned (it already exists). Self-serve learners: make "
                "sure your database user is allowed to create schemas."
            )
            raise                                  # re-raise so the problem is not hidden

    def write_own(self, df: pd.DataFrame, table: str, if_exists: str = "replace") -> None:
        """Write a DataFrame into a table in YOUR schema.

        if_exists="replace" is the default on purpose: it makes a pipeline
        idempotent. Running it again rebuilds the same table instead of stacking
        a second copy of every row on top of the first. Pipelines get re-run, so
        re-running has to be safe.
        """
        self.ensure_own_schema()                   # never write into a schema that is missing
        df.to_sql(
            table,                                 # the table name to create/replace
            self.engine,                           # the connection to use
            schema=self.own_schema,                # IMPORTANT: your schema, never the source
            if_exists=if_exists,                   # "replace" rebuilds; "append" adds
            index=False,                           # do not write pandas' row numbers as a column
        )
        self.log.info(
            f"Wrote {len(df)} rows to {self.own_schema}.{table} (if_exists={if_exists})"
        )

    def log_run(
        self,
        pipeline: str,                             # the name of the pipeline that ran
        rows_in: int,                              # how many rows it started with
        rows_out: int,                             # how many it produced
        rows_repaired: int = 0,                    # how many it fixed rather than dropped
        rows_dropped: int = 0,                     # how many it removed
        status: str = "success",
        note: str | None = None,
    ) -> None:
        """Append one row to an etl_runs audit table in YOUR schema.

        This is the simple, honest record of what a pipeline did each time it
        ran. It is append-only on purpose: the run history is meant to grow, so
        we use if_exists="append", not "replace".
        """
        entry = pd.DataFrame([{                    # a one-row DataFrame is the easiest thing to write
            "pipeline": pipeline,
            "rows_in": rows_in,
            "rows_out": rows_out,
            "rows_repaired": rows_repaired,
            "rows_dropped": rows_dropped,
            "status": status,
            "note": note,
            "run_at": pd.Timestamp.utcnow(),       # timestamp in UTC, the safe choice for logs
        }])
        self.ensure_own_schema()
        entry.to_sql("etl_runs", self.engine, schema=self.own_schema,
                     if_exists="append", index=False)
        self.log.info(f"Logged run of '{pipeline}' to {self.own_schema}.etl_runs")


# A ready-to-use instance built from your config, so most code can simply do:
#   from darko_data import db
# Advanced users who want a different database can still build their own
# Database(engine=...) and pass it where it is needed.
db = Database()

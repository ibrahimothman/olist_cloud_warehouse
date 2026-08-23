"""One additive nullable column, applied once mid-run. Details stay sealed."""

from __future__ import annotations

from datetime import date

from psycopg import Connection, sql
from psycopg.rows import dict_row

from source_simulator.private.events import record_anomaly_event
from source_simulator.private.schedule import (
    SCENARIO_SCHEMA_DRIFT,
    schema_drift_dates,
)
from source_simulator.public.clock import technical_datetime
from source_simulator.public.ids import make_id

DRIFT_SCHEMA = "ops_olist"
DRIFT_TABLE = "customers"
DRIFT_COLUMN = "phone"
DRIFT_TYPE = "text"


def drifted_value(customer_id: str) -> str:
    digits = "".join(character for character in customer_id if character.isdigit())
    return "+5511" + digits[:8].ljust(8, "0")


def drift_date_for(seed_ref: str) -> date:
    dates = schema_drift_dates(seed_ref)
    if len(dates) != 1:
        raise RuntimeError("schema drift must be scheduled once")
    return next(iter(dates))


def column_exists(conn: Connection) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
              AND column_name = %s
            """,
            (DRIFT_SCHEMA, DRIFT_TABLE, DRIFT_COLUMN),
        )
        return cur.fetchone() is not None


def assert_schema_drift_preconditions(conn: Connection) -> None:
    if column_exists(conn):
        raise RuntimeError("schema drift precondition failed: column already present")


def apply_schema_drift(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    seq: int,
) -> str:
    if column_exists(conn):
        raise RuntimeError(
            f"schema drift column already present on {sim_date.isoformat()}"
        )
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("ALTER TABLE {}.{} ADD COLUMN {} {}").format(
                sql.Identifier(DRIFT_SCHEMA),
                sql.Identifier(DRIFT_TABLE),
                sql.Identifier(DRIFT_COLUMN),
                sql.SQL(DRIFT_TYPE),
            )
        )
    if not column_exists(conn):
        raise RuntimeError("schema drift column was not created")
    if _populated_count(conn) != 0:
        raise RuntimeError("schema drift backfilled existing rows")

    event_id = make_id("anomaly", seed_ref, sim_date, seq)
    record_anomaly_event(
        conn,
        event_id=event_id,
        run_id=run_id,
        sim_date=sim_date,
        scenario_code=SCENARIO_SCHEMA_DRIFT,
        entity_type="schema",
        entity_id=f"{DRIFT_SCHEMA}.{DRIFT_TABLE}",
        related_ids={
            "column": DRIFT_COLUMN,
            "data_type": DRIFT_TYPE,
            "nullable": True,
        },
        before_state={"has_column": False},
        after_state={"has_column": True, "nullable": True, "populated": False},
    )
    return event_id


def populate_schema_drift_column(
    conn: Connection,
    *,
    seed_ref: str,
    sim_date: date,
) -> int:
    if sim_date <= drift_date_for(seed_ref):
        return 0
    if not column_exists(conn):
        raise RuntimeError(
            "schema drift column missing after its processing day"
        )
    technical = technical_datetime(sim_date)
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL(
                """
                SELECT customer_id
                FROM {}.{}
                WHERE {} IS NULL
                  AND (created_at = %s OR updated_at = %s)
                ORDER BY customer_id
                """
            ).format(
                sql.Identifier(DRIFT_SCHEMA),
                sql.Identifier(DRIFT_TABLE),
                sql.Identifier(DRIFT_COLUMN),
            ),
            (technical, technical),
        )
        customer_ids = [row[0] for row in cur.fetchall()]
        for customer_id in customer_ids:
            cur.execute(
                sql.SQL(
                    """
                    UPDATE {}.{}
                    SET {} = %s
                    WHERE customer_id = %s
                    """
                ).format(
                    sql.Identifier(DRIFT_SCHEMA),
                    sql.Identifier(DRIFT_TABLE),
                    sql.Identifier(DRIFT_COLUMN),
                ),
                (drifted_value(customer_id), customer_id),
            )
    return len(customer_ids)


def validate_schema_drift_effects(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT event_id, entity_id, related_ids, before_state, after_state
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND sim_date = %s
              AND scenario_code = %s
            ORDER BY event_id
            """,
            (run_id, sim_date, SCENARIO_SCHEMA_DRIFT),
        )
        events = cur.fetchall()
    if len(events) != 1:
        raise RuntimeError(
            f"schema drift postcondition failed: expected one event on "
            f"{sim_date.isoformat()}"
        )
    event = events[0]
    if event["entity_id"] != f"{DRIFT_SCHEMA}.{DRIFT_TABLE}":
        raise RuntimeError("schema drift postcondition failed: wrong entity")
    if event["related_ids"].get("column") != DRIFT_COLUMN:
        raise RuntimeError("schema drift postcondition failed: wrong column")
    if event["before_state"].get("has_column") or not event["after_state"].get(
        "has_column"
    ):
        raise RuntimeError("schema drift postcondition failed: column state")
    if not column_exists(conn):
        raise RuntimeError("schema drift postcondition failed: column missing")
    if not _column_is_nullable(conn):
        raise RuntimeError("schema drift postcondition failed: column not nullable")
    if _populated_count(conn) != 0:
        raise RuntimeError(
            "schema drift postcondition failed: existing rows were backfilled"
        )


def validate_schema_drift_state(
    conn: Connection,
    *,
    seed_ref: str,
    sim_date: date,
) -> None:
    drift_date = drift_date_for(seed_ref)
    exists = column_exists(conn)
    if sim_date < drift_date:
        if exists:
            raise RuntimeError(
                "schema drift column appeared before its processing day"
            )
        return
    if not exists:
        raise RuntimeError("schema drift column missing on or after its day")
    if not _column_is_nullable(conn):
        raise RuntimeError("schema drift column is not nullable")
    cutoff = technical_datetime(drift_date)
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL(
                """
                SELECT count(*)
                FROM {}.{}
                WHERE {} IS NOT NULL
                  AND created_at <= %s
                  AND updated_at <= %s
                """
            ).format(
                sql.Identifier(DRIFT_SCHEMA),
                sql.Identifier(DRIFT_TABLE),
                sql.Identifier(DRIFT_COLUMN),
            ),
            (cutoff, cutoff),
        )
        backfilled = int(cur.fetchone()[0])
    if backfilled:
        raise RuntimeError(
            "schema drift backfilled rows that existed at the change"
        )
    if sim_date > drift_date and _today_untouched_nulls(conn, sim_date):
        raise RuntimeError(
            "schema drift did not populate rows written after the change"
        )


def _column_is_nullable(conn: Connection) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT is_nullable
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
              AND column_name = %s
            """,
            (DRIFT_SCHEMA, DRIFT_TABLE, DRIFT_COLUMN),
        )
        row = cur.fetchone()
    return row is not None and row[0] == "YES"


def _populated_count(conn: Connection) -> int:
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT count(*) FROM {}.{} WHERE {} IS NOT NULL").format(
                sql.Identifier(DRIFT_SCHEMA),
                sql.Identifier(DRIFT_TABLE),
                sql.Identifier(DRIFT_COLUMN),
            )
        )
        return int(cur.fetchone()[0])


def _today_untouched_nulls(conn: Connection, sim_date: date) -> bool:
    technical = technical_datetime(sim_date)
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL(
                """
                SELECT count(*)
                FROM {}.{}
                WHERE {} IS NULL
                  AND (created_at = %s OR updated_at = %s)
                """
            ).format(
                sql.Identifier(DRIFT_SCHEMA),
                sql.Identifier(DRIFT_TABLE),
                sql.Identifier(DRIFT_COLUMN),
            ),
            (technical, technical),
        )
        return int(cur.fetchone()[0]) > 0

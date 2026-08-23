"""Create, lock, and advance simulator_control.runs."""

from __future__ import annotations

from datetime import date, datetime, timezone

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.clock import (
    END_DATE,
    GENERATOR_VERSION,
    START_DATE,
    next_sim_date,
    technical_datetime,
)
from source_simulator.public.ids import make_id

STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"


def run_id_for(seed_ref: str) -> str:
    return make_id("run", seed_ref, START_DATE, 0)


def get_run(conn: Connection, run_id: str) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT run_id, generator_version, start_date, end_date,
                   last_completed_date, status, seed_ref
            FROM simulator_control.runs
            WHERE run_id = %s
            """,
            (run_id,),
        )
        return cur.fetchone()


def ensure_run(conn: Connection, seed_ref: str) -> dict:
    run_id = run_id_for(seed_ref)
    existing = get_run(conn, run_id)
    if existing is not None:
        return existing

    now = datetime.now(timezone.utc)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO simulator_control.runs (
                run_id,
                generator_version,
                start_date,
                end_date,
                last_completed_date,
                status,
                seed_ref,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, NULL, %s, %s, %s, %s)
            """,
            (
                run_id,
                GENERATOR_VERSION,
                START_DATE,
                END_DATE,
                STATUS_RUNNING,
                seed_ref,
                now,
                now,
            ),
        )
    conn.commit()
    created = get_run(conn, run_id)
    if created is None:
        raise RuntimeError(f"failed to create simulator run {run_id}")
    return created


def lock_run(conn: Connection, run_id: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT run_id, generator_version, start_date, end_date,
                   last_completed_date, status, seed_ref
            FROM simulator_control.runs
            WHERE run_id = %s
            FOR UPDATE
            """,
            (run_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(f"simulator run {run_id} does not exist")
    return row


def complete_day(conn: Connection, run_id: str, sim_date: date) -> None:
    expected = None
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT last_completed_date
            FROM simulator_control.runs
            WHERE run_id = %s
            """,
            (run_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError(f"simulator run {run_id} does not exist")
        expected = next_sim_date(row["last_completed_date"])

    if expected != sim_date:
        raise RuntimeError(
            f"run {run_id} expected {expected}, attempted {sim_date}"
        )

    finished = sim_date == END_DATE
    status = STATUS_COMPLETED if finished else STATUS_RUNNING
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE simulator_control.runs
            SET last_completed_date = %s,
                status = %s,
                updated_at = %s
            WHERE run_id = %s
            """,
            (sim_date, status, technical_datetime(sim_date), run_id),
        )

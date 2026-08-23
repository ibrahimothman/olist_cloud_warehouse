"""Run normal-path SQL checks before committing a simulated day."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from psycopg import Connection

from source_simulator.public.clock import technical_datetime
from source_simulator.public.orders import daily_order_count
from source_simulator.public.rng import STREAM_ORDER_COUNT, stream_rng

CHECKS_PATH = Path(__file__).resolve().parents[2] / "sql" / "009_validate_simulator_day.sql"


def parse_named_queries(sql: str) -> tuple[tuple[str, str], ...]:
    checks: list[tuple[str, str]] = []
    name: str | None = None
    buf: list[str] = []
    for line in sql.splitlines():
        if line.startswith("-- name:"):
            if name is not None:
                query = "\n".join(buf).strip().rstrip(";")
                if query:
                    checks.append((name, query))
            name = line.split(":", 1)[1].strip()
            buf = []
            continue
        if name is not None:
            buf.append(line)
    if name is not None:
        query = "\n".join(buf).strip().rstrip(";")
        if query:
            checks.append((name, query))
    return tuple(checks)


def load_named_queries() -> tuple[tuple[str, str], ...]:
    return parse_named_queries(CHECKS_PATH.read_text(encoding="utf-8"))


def validate_normal_writes(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
) -> None:
    params = {
        "run_id": run_id,
        "sim_date": sim_date,
        "technical": technical_datetime(sim_date),
    }
    with conn.cursor() as cur:
        for name, query in load_named_queries():
            cur.execute(query, params)
            rows = cur.fetchall()
            if rows:
                raise RuntimeError(
                    f"normal-path validation failed ({name}) "
                    f"on {sim_date.isoformat()}: {rows[:5]}"
                )

    planned = daily_order_count(stream_rng(seed_ref, sim_date, STREAM_ORDER_COUNT))
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*)
            FROM simulator_control.generated_orders
            WHERE run_id = %s
              AND sim_created_date = %s
            """,
            (run_id, sim_date),
        )
        actual = cur.fetchone()[0]
    if actual != planned:
        raise RuntimeError(
            f"normal-path validation failed (daily_order_count) "
            f"on {sim_date.isoformat()}: planned={planned} actual={actual}"
        )

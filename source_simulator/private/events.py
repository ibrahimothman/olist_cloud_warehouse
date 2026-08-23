"""Insert private anomaly evidence on the caller's open transaction."""

from __future__ import annotations

from datetime import date
from typing import Any

from psycopg import Connection
from psycopg.types.json import Json

from source_simulator.public.clock import GENERATOR_VERSION, technical_datetime


def record_anomaly_event(
    conn: Connection,
    *,
    event_id: str,
    run_id: str,
    sim_date: date,
    scenario_code: str,
    entity_type: str,
    entity_id: str,
    related_ids: dict[str, Any] | None = None,
    before_state: dict[str, Any],
    after_state: dict[str, Any],
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO simulator_control.anomaly_events (
                event_id,
                run_id,
                sim_date,
                scenario_code,
                entity_type,
                entity_id,
                related_ids,
                before_state,
                after_state,
                generator_version,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                event_id,
                run_id,
                sim_date,
                scenario_code,
                entity_type,
                entity_id,
                Json(related_ids or {}),
                Json(before_state),
                Json(after_state),
                GENERATOR_VERSION,
                technical_datetime(sim_date),
            ),
        )


def count_anomaly_events(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*)
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND sim_date = %s
            """,
            (run_id, sim_date),
        )
        row = cur.fetchone()
    return int(row[0]) if row is not None else 0

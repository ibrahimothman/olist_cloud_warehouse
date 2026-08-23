"""Public hook into the sealed anomaly runner. No schedules live here."""

from __future__ import annotations

from datetime import date

from psycopg import Connection

from source_simulator.private.runner import apply_scheduled_anomalies
from source_simulator.private.validate import (
    validate_anomaly_effects,
    validate_anomaly_preconditions,
)
from source_simulator.public.baskets import BasketTemplate


def apply_sealed_anomalies(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    templates: tuple[BasketTemplate, ...] = (),
) -> int:
    validate_anomaly_preconditions(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
        templates=templates,
    )
    return apply_scheduled_anomalies(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
        templates=templates,
    )


def validate_sealed_anomalies(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
) -> None:
    validate_anomaly_effects(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
    )

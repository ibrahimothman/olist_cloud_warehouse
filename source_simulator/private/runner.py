"""Sealed anomaly runner. Uses the caller's transaction; does not commit."""

from __future__ import annotations

from datetime import date

from psycopg import Connection

from source_simulator.private.backdated_address import apply_backdated_address
from source_simulator.private.backfilled_order import apply_backfilled_order
from source_simulator.private.duplicate_identity import apply_duplicate_identity
from source_simulator.private.schema_drift import (
    apply_schema_drift,
    populate_schema_drift_column,
)
from source_simulator.private.stale_updated_at import apply_stale_updated_at
from source_simulator.private.schedule import (
    SCENARIO_BACKDATED_ADDRESS,
    SCENARIO_BACKFILLED_ORDER,
    SCENARIO_DUPLICATE_IDENTITY,
    SCENARIO_SCHEMA_DRIFT,
    SCENARIO_STALE_UPDATED_AT,
    scheduled_scenarios,
)
from source_simulator.public.baskets import BasketTemplate


def apply_scheduled_anomalies(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    templates: tuple[BasketTemplate, ...] = (),
) -> int:
    applied = 0
    for seq, scenario_code in enumerate(scheduled_scenarios(sim_date, seed_ref)):
        if scenario_code == SCENARIO_BACKDATED_ADDRESS:
            apply_backdated_address(
                conn,
                run_id=run_id,
                seed_ref=seed_ref,
                sim_date=sim_date,
                seq=seq,
            )
        elif scenario_code == SCENARIO_BACKFILLED_ORDER:
            apply_backfilled_order(
                conn,
                run_id=run_id,
                seed_ref=seed_ref,
                sim_date=sim_date,
                seq=seq,
                templates=templates,
            )
        elif scenario_code == SCENARIO_DUPLICATE_IDENTITY:
            apply_duplicate_identity(
                conn,
                run_id=run_id,
                seed_ref=seed_ref,
                sim_date=sim_date,
                seq=seq,
            )
        elif scenario_code == SCENARIO_STALE_UPDATED_AT:
            apply_stale_updated_at(
                conn,
                run_id=run_id,
                seed_ref=seed_ref,
                sim_date=sim_date,
                seq=seq,
            )
        elif scenario_code == SCENARIO_SCHEMA_DRIFT:
            apply_schema_drift(
                conn,
                run_id=run_id,
                seed_ref=seed_ref,
                sim_date=sim_date,
                seq=seq,
            )
        else:
            raise RuntimeError(
                f"no handler for scheduled scenario {scenario_code!r} "
                f"on {sim_date.isoformat()}"
            )
        applied += 1
    populate_schema_drift_column(conn, seed_ref=seed_ref, sim_date=sim_date)
    return applied

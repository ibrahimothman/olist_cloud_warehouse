"""Private preconditions and postconditions for scheduled anomalies."""

from __future__ import annotations

from datetime import date

from psycopg import Connection

from source_simulator.private.backdated_address import (
    assert_backdated_address_preconditions,
    validate_backdated_address_effects,
)
from source_simulator.private.backfilled_order import (
    assert_backfilled_order_preconditions,
    validate_backfilled_order_effects,
)
from source_simulator.private.duplicate_identity import (
    assert_duplicate_identity_preconditions,
    validate_duplicate_identity_effects,
)
from source_simulator.private.events import count_anomaly_events
from source_simulator.private.schema_drift import (
    assert_schema_drift_preconditions,
    validate_schema_drift_effects,
    validate_schema_drift_state,
)
from source_simulator.private.schedule import (
    SCENARIO_BACKDATED_ADDRESS,
    SCENARIO_BACKFILLED_ORDER,
    SCENARIO_DUPLICATE_IDENTITY,
    SCENARIO_SCHEMA_DRIFT,
    SCENARIO_STALE_UPDATED_AT,
    scheduled_scenarios,
)
from source_simulator.private.stale_updated_at import (
    assert_stale_updated_at_preconditions,
    validate_stale_updated_at_effects,
)
from source_simulator.public.baskets import BasketTemplate
from source_simulator.public.repeats import validate_due_reservations_fulfilled


def scheduled_anomaly_count(seed_ref: str, sim_date: date) -> int:
    return len(scheduled_scenarios(sim_date, seed_ref))


def validate_anomaly_preconditions(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    templates: tuple[BasketTemplate, ...] = (),
) -> None:
    for scenario_code in scheduled_scenarios(sim_date, seed_ref):
        if scenario_code == SCENARIO_BACKDATED_ADDRESS:
            assert_backdated_address_preconditions(
                conn,
                sim_date,
                run_id=run_id,
            )
        elif scenario_code == SCENARIO_BACKFILLED_ORDER:
            assert_backfilled_order_preconditions(conn, templates=templates)
        elif scenario_code == SCENARIO_DUPLICATE_IDENTITY:
            assert_duplicate_identity_preconditions(conn)
        elif scenario_code == SCENARIO_STALE_UPDATED_AT:
            assert_stale_updated_at_preconditions(conn, sim_date=sim_date)
        elif scenario_code == SCENARIO_SCHEMA_DRIFT:
            assert_schema_drift_preconditions(conn)
        else:
            raise RuntimeError(
                f"no precondition check for scenario {scenario_code!r}"
            )


def validate_anomaly_effects(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
) -> None:
    expected = scheduled_anomaly_count(seed_ref, sim_date)
    actual = count_anomaly_events(conn, run_id=run_id, sim_date=sim_date)
    if actual != expected:
        raise RuntimeError(
            f"private anomaly validation failed on {sim_date.isoformat()}: "
            f"expected={expected} actual={actual}"
        )
    validate_due_reservations_fulfilled(
        conn,
        run_id=run_id,
        sim_date=sim_date,
    )
    codes = scheduled_scenarios(sim_date, seed_ref)
    if SCENARIO_BACKDATED_ADDRESS in codes:
        validate_backdated_address_effects(
            conn,
            run_id=run_id,
            sim_date=sim_date,
        )
    if SCENARIO_BACKFILLED_ORDER in codes:
        validate_backfilled_order_effects(
            conn,
            run_id=run_id,
            sim_date=sim_date,
        )
    if SCENARIO_DUPLICATE_IDENTITY in codes:
        validate_duplicate_identity_effects(
            conn,
            run_id=run_id,
            sim_date=sim_date,
        )
    if SCENARIO_STALE_UPDATED_AT in codes:
        validate_stale_updated_at_effects(
            conn,
            run_id=run_id,
            sim_date=sim_date,
        )
    if SCENARIO_SCHEMA_DRIFT in codes:
        validate_schema_drift_effects(
            conn,
            run_id=run_id,
            sim_date=sim_date,
        )
    validate_schema_drift_state(
        conn,
        seed_ref=seed_ref,
        sim_date=sim_date,
    )

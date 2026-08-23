"""One atomic simulated day: normal ops, public validate, sealed anomalies."""

from __future__ import annotations

from datetime import date

from psycopg import Connection

from source_simulator.public.anomalies import apply_sealed_anomalies, validate_sealed_anomalies
from source_simulator.public.baskets import BasketTemplate, load_basket_templates
from source_simulator.public.clock import next_sim_date
from source_simulator.public.address_sequences import (
    ensure_address_sequences,
    open_due_before_reservations,
    record_sequence_fulfillment,
    validate_address_sequences,
)
from source_simulator.public.customers import apply_customer_mutations
from source_simulator.public.product_sequences import (
    apply_due_product_changes,
    ensure_product_sequences,
    record_product_fulfillment,
    validate_product_sequences,
)
from source_simulator.public.lifecycle import advance_orders_for_day
from source_simulator.public.orders import ActiveCustomer, create_orders_for_day, load_active_customers
from source_simulator.public.runs import complete_day, lock_run
from source_simulator.public.validate import validate_normal_writes


def apply_normal_day(
    conn: Connection,
    run_id: str,
    sim_date: date,
    *,
    seed_ref: str,
    templates: tuple[BasketTemplate, ...],
    customers: tuple[ActiveCustomer, ...],
) -> int:
    ensure_address_sequences(conn, run_id=run_id, seed_ref=seed_ref)
    ensure_product_sequences(conn, run_id=run_id, seed_ref=seed_ref)
    open_due_before_reservations(conn, run_id=run_id, sim_date=sim_date)
    apply_customer_mutations(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
    )
    apply_due_product_changes(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
    )
    advance_orders_for_day(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
    )
    customers = load_active_customers(conn)
    created = create_orders_for_day(
        conn,
        run_id=run_id,
        seed_ref=seed_ref,
        sim_date=sim_date,
        templates=templates,
        customers=customers,
    )
    record_sequence_fulfillment(conn, run_id=run_id)
    record_product_fulfillment(conn, run_id=run_id, sim_date=sim_date)
    validate_address_sequences(conn, run_id=run_id, sim_date=sim_date)
    validate_product_sequences(conn, run_id=run_id, sim_date=sim_date)
    return created


def simulate_day(
    conn: Connection,
    run_id: str,
    *,
    templates: tuple[BasketTemplate, ...] = (),
    customers: tuple[ActiveCustomer, ...] = (),
) -> date | None:
    """
    Process the next simulated date in one transaction.

    Returns the date committed, or None if the run is already finished.
    """
    with conn.transaction():
        run = lock_run(conn, run_id)
        if run["status"] == "completed":
            return None
        if run["status"] == "failed":
            raise RuntimeError(f"simulator run {run_id} is marked failed")

        sim_date = next_sim_date(run["last_completed_date"])
        if sim_date is None:
            return None

        apply_normal_day(
            conn,
            run_id,
            sim_date,
            seed_ref=run["seed_ref"],
            templates=templates,
            customers=customers,
        )
        validate_normal_writes(
            conn,
            run_id=run_id,
            seed_ref=run["seed_ref"],
            sim_date=sim_date,
        )
        apply_sealed_anomalies(
            conn,
            run_id=run_id,
            seed_ref=run["seed_ref"],
            sim_date=sim_date,
            templates=templates,
        )
        validate_sealed_anomalies(
            conn,
            run_id=run_id,
            seed_ref=run["seed_ref"],
            sim_date=sim_date,
        )
        complete_day(conn, run_id, sim_date)
        return sim_date


def simulate_until_done(
    conn: Connection,
    run_id: str,
    *,
    max_days: int | None = None,
) -> int:
    if max_days is not None and max_days < 1:
        raise ValueError("max_days must be a positive integer")
    templates = load_basket_templates(conn)
    days_committed = 0
    while True:
        if max_days is not None and days_committed >= max_days:
            return days_committed
        customers = load_active_customers(conn)
        committed = simulate_day(
            conn,
            run_id,
            templates=templates,
            customers=customers,
        )
        if committed is None:
            return days_committed
        days_committed += 1
        print(f"committed simulated day {committed.isoformat()}", flush=True)

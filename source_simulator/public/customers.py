"""Normal customer mutations: address changes, email corrections, soft deletes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from random import Random

from psycopg import Connection

from source_simulator.public.clock import business_datetime, technical_datetime
from source_simulator.public.ids import corrected_email
from source_simulator.public.orders import ActiveCustomer, load_active_customers
from source_simulator.public.rng import (
    STREAM_ADDRESS,
    STREAM_DELETE,
    STREAM_EMAIL,
    stream_rng,
)

MIN_DAILY_ADDRESS = 1
MAX_DAILY_ADDRESS = 2
EMAIL_CORRECTION_PROBABILITY = 1 / 3
SOFT_DELETE_PROBABILITY = 1 / 6


@dataclass(frozen=True)
class MutationCounts:
    address_changes: int
    email_corrections: int
    soft_deletes: int


def daily_address_count(rng: Random) -> int:
    return rng.randint(MIN_DAILY_ADDRESS, MAX_DAILY_ADDRESS)


def daily_email_count(rng: Random) -> int:
    return 1 if rng.random() < EMAIL_CORRECTION_PROBABILITY else 0


def daily_delete_count(rng: Random) -> int:
    return 1 if rng.random() < SOFT_DELETE_PROBABILITY else 0


def pick_unmutated(
    rng: Random,
    customers: tuple[ActiveCustomer, ...],
    mutated: set[str],
) -> ActiveCustomer:
    eligible = [customer for customer in customers if customer.customer_id not in mutated]
    if not eligible:
        raise RuntimeError("no unmutated active customers remain")
    return rng.choice(eligible)


def pick_different_location(
    rng: Random,
    current: ActiveCustomer,
    customers: tuple[ActiveCustomer, ...],
) -> tuple[str, str, str]:
    current_location = (current.zip_code_prefix, current.city, current.state)
    alternatives = [
        (customer.zip_code_prefix, customer.city, customer.state)
        for customer in customers
        if (customer.zip_code_prefix, customer.city, customer.state)
        != current_location
    ]
    if not alternatives:
        raise RuntimeError("no alternative location tuple available")
    return rng.choice(alternatives)


def apply_customer_mutations(
    conn: Connection,
    *,
    seed_ref: str,
    sim_date: date,
    run_id: str | None = None,
) -> MutationCounts:
    customers = load_active_customers(conn)
    if not customers:
        raise RuntimeError("no active customers loaded")

    mutated: set[str] = set()
    planned_changes = 0
    if run_id is not None:
        from source_simulator.public.address_sequences import (
            apply_due_address_changes,
            protected_sequence_ids,
        )
        from source_simulator.public.repeats import reserved_customer_ids

        mutated.update(reserved_customer_ids(conn, run_id))
        mutated.update(protected_sequence_ids(conn, run_id, sim_date))
    address_rng = stream_rng(seed_ref, sim_date, STREAM_ADDRESS)
    email_rng = stream_rng(seed_ref, sim_date, STREAM_EMAIL)
    delete_rng = stream_rng(seed_ref, sim_date, STREAM_DELETE)
    technical = technical_datetime(sim_date)

    address_changes = daily_address_count(address_rng)
    if run_id is not None:
        planned_changes = apply_due_address_changes(
            conn,
            run_id=run_id,
            sim_date=sim_date,
            customers=customers,
            rng=address_rng,
            mutated=mutated,
            technical=technical,
        )
        if planned_changes > address_changes:
            raise RuntimeError(
                f"address sequences need {planned_changes} changes on "
                f"{sim_date.isoformat()}, but the day only planned "
                f"{address_changes}"
            )
    for _ in range(address_changes - planned_changes):
        customer = pick_unmutated(address_rng, customers, mutated)
        zip_code_prefix, city, state = pick_different_location(
            address_rng,
            customer,
            customers,
        )
        event_at = business_datetime(
            sim_date,
            hour=address_rng.randint(0, 23),
            minute=address_rng.randint(0, 59),
            second=address_rng.randint(0, 59),
        )
        _update_address(
            conn,
            customer_id=customer.customer_id,
            zip_code_prefix=zip_code_prefix,
            city=city,
            state=state,
            address_effective_at=event_at,
            technical=technical,
        )
        mutated.add(customer.customer_id)

    email_corrections = daily_email_count(email_rng)
    for _ in range(email_corrections):
        customer = pick_unmutated(email_rng, customers, mutated)
        _update_email(
            conn,
            customer_id=customer.customer_id,
            email=corrected_email(customer.customer_id, sim_date),
            technical=technical,
        )
        mutated.add(customer.customer_id)

    soft_deletes = daily_delete_count(delete_rng)
    for _ in range(soft_deletes):
        customer = pick_unmutated(delete_rng, customers, mutated)
        _soft_delete(
            conn,
            customer_id=customer.customer_id,
            technical=technical,
        )
        mutated.add(customer.customer_id)

    return MutationCounts(address_changes, email_corrections, soft_deletes)


def _update_address(
    conn: Connection,
    *,
    customer_id: str,
    zip_code_prefix: str,
    city: str,
    state: str,
    address_effective_at: datetime,
    technical: datetime,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.customers
            SET zip_code_prefix = %s,
                city = %s,
                state = %s,
                address_effective_at = %s,
                updated_at = %s
            WHERE customer_id = %s
              AND is_deleted = false
            """,
            (
                zip_code_prefix,
                city,
                state,
                address_effective_at,
                technical,
                customer_id,
            ),
        )


def _update_email(
    conn: Connection,
    *,
    customer_id: str,
    email: str,
    technical: datetime,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.customers
            SET email = %s,
                updated_at = %s
            WHERE customer_id = %s
              AND is_deleted = false
            """,
            (email, technical, customer_id),
        )


def _soft_delete(
    conn: Connection,
    *,
    customer_id: str,
    technical: datetime,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.customers
            SET is_deleted = true,
                deleted_at = %s,
                updated_at = %s
            WHERE customer_id = %s
              AND is_deleted = false
            """,
            (technical, technical, customer_id),
        )

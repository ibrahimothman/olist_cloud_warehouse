"""Guaranteed normal address SCD sequences. Uses existing mutation and order budgets."""

from __future__ import annotations

from datetime import date

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.clock import (
    START_DATE,
    business_datetime,
    simulated_dates,
    technical_datetime,
)
from source_simulator.public.customers import (
    ActiveCustomer,
    pick_different_location,
    _update_address,
)
from source_simulator.public.planning import after_fact_date, plan_sequence_dates
from source_simulator.public.repeats import reserve_repeat
from source_simulator.public.rng import STREAM_ADDRESS_SEQUENCE, schedule_rng

ADDRESS_SEQUENCE_COUNT = 10


def ensure_address_sequences(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
) -> int:
    existing = _sequence_count(conn, run_id)
    if existing:
        return existing

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id, zip_code_prefix, city, state
            FROM ops_olist.customers
            WHERE is_deleted = false
            ORDER BY customer_id
            """
        )
        rows = cur.fetchall()
    if len(rows) < ADDRESS_SEQUENCE_COUNT:
        raise RuntimeError("not enough active customers for address sequences")

    rng = schedule_rng(seed_ref, STREAM_ADDRESS_SEQUENCE)
    pairs = plan_sequence_dates(rng, simulated_dates(), ADDRESS_SEQUENCE_COUNT)
    chosen = rng.sample(rows, ADDRESS_SEQUENCE_COUNT)
    created = technical_datetime(START_DATE)
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO simulator_control.address_sequences (
                run_id, customer_id, before_date, change_date,
                before_zip_code_prefix, before_city, before_state, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    run_id,
                    row["customer_id"],
                    before_date,
                    change_date,
                    row["zip_code_prefix"],
                    row["city"],
                    row["state"],
                    created,
                )
                for row, (before_date, change_date) in zip(chosen, pairs)
            ],
        )
    return ADDRESS_SEQUENCE_COUNT


def protected_sequence_ids(
    conn: Connection,
    run_id: str,
    sim_date: date,
) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM simulator_control.address_sequences
            WHERE run_id = %s
              AND after_order_id IS NULL
              AND change_date <> %s
            """,
            (run_id, sim_date),
        )
        return {row[0] for row in cur.fetchall()}


def open_due_before_reservations(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM simulator_control.address_sequences
            WHERE run_id = %s
              AND before_date = %s
              AND before_order_id IS NULL
            ORDER BY customer_id
            """,
            (run_id, sim_date),
        )
        customer_ids = [row[0] for row in cur.fetchall()]
    for customer_id in customer_ids:
        if not _has_open_reservation(conn, run_id, customer_id, sim_date):
            reserve_repeat(
                conn,
                run_id=run_id,
                customer_id=customer_id,
                sim_date=sim_date,
                fulfill_on=sim_date,
            )
    return len(customer_ids)


def apply_due_address_changes(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
    customers: tuple[ActiveCustomer, ...],
    rng,
    mutated: set[str],
    technical,
) -> int:
    due = _due_change_rows(conn, run_id, sim_date)
    if not due:
        return 0
    by_id = {customer.customer_id: customer for customer in customers}
    for row in due:
        customer = by_id.get(row["customer_id"])
        if customer is None:
            raise RuntimeError(
                f"address sequence target {row['customer_id']} is not active "
                f"on {sim_date.isoformat()}"
            )
        zip_code_prefix, city, state = pick_different_location(
            rng,
            customer,
            customers,
        )
        event_at = business_datetime(
            sim_date,
            hour=rng.randint(0, 23),
            minute=rng.randint(0, 59),
            second=rng.randint(0, 59),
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
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE simulator_control.address_sequences
                SET after_zip_code_prefix = %s,
                    after_city = %s,
                    after_state = %s
                WHERE run_id = %s
                  AND customer_id = %s
                """,
                (
                    zip_code_prefix,
                    city,
                    state,
                    run_id,
                    customer.customer_id,
                ),
            )
        reserve_repeat(
            conn,
            run_id=run_id,
            customer_id=customer.customer_id,
            sim_date=sim_date,
            fulfill_on=after_fact_date(sim_date),
        )
        mutated.add(customer.customer_id)
    return len(due)


def record_sequence_fulfillment(
    conn: Connection,
    *,
    run_id: str,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE simulator_control.address_sequences AS seq
            SET before_order_id = reserved.fulfilled_order_id
            FROM simulator_control.reserved_repeats AS reserved
            WHERE seq.run_id = reserved.run_id
              AND seq.customer_id = reserved.customer_id
              AND reserved.not_before_date = seq.before_date
              AND reserved.fulfilled_order_id IS NOT NULL
              AND seq.before_order_id IS NULL
              AND seq.run_id = %s
            """,
            (run_id,),
        )
        cur.execute(
            """
            UPDATE simulator_control.address_sequences AS seq
            SET after_order_id = reserved.fulfilled_order_id
            FROM simulator_control.reserved_repeats AS reserved
            WHERE seq.run_id = reserved.run_id
              AND seq.customer_id = reserved.customer_id
              AND reserved.not_before_date = seq.change_date + 1
              AND reserved.fulfilled_order_id IS NOT NULL
              AND seq.after_order_id IS NULL
              AND seq.run_id = %s
            """,
            (run_id,),
        )


def validate_address_sequences(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT seq.customer_id, seq.before_date, seq.change_date,
                   seq.before_zip_code_prefix, seq.before_city, seq.before_state,
                   seq.after_zip_code_prefix, seq.after_city, seq.after_state,
                   seq.before_order_id, seq.after_order_id,
                   before_order.shipping_zip_code_prefix AS before_ship_zip,
                   before_order.shipping_city AS before_ship_city,
                   before_order.shipping_state AS before_ship_state,
                   after_order.shipping_zip_code_prefix AS after_ship_zip,
                   after_order.shipping_city AS after_ship_city,
                   after_order.shipping_state AS after_ship_state
            FROM simulator_control.address_sequences seq
            LEFT JOIN ops_olist.orders before_order
              ON before_order.order_id = seq.before_order_id
            LEFT JOIN ops_olist.orders after_order
              ON after_order.order_id = seq.after_order_id
            WHERE seq.run_id = %s
              AND (
                  seq.before_date <= %s
                  OR seq.change_date <= %s
              )
            ORDER BY seq.customer_id
            """,
            (run_id, sim_date, sim_date),
        )
        rows = cur.fetchall()
    for row in rows:
        if row["before_date"] <= sim_date and row["before_order_id"] is None:
            raise RuntimeError(
                f"address sequence {row['customer_id']} missing the before "
                f"order on {sim_date.isoformat()}"
            )
        if (
            after_fact_date(row["change_date"]) <= sim_date
            and row["after_order_id"] is None
        ):
            raise RuntimeError(
                f"address sequence {row['customer_id']} missing the after "
                f"order on {sim_date.isoformat()}"
            )
        if row["before_order_id"] is None or row["after_order_id"] is None:
            continue
        if (
            row["before_ship_zip"] != row["before_zip_code_prefix"]
            or row["before_ship_city"] != row["before_city"]
            or row["before_ship_state"] != row["before_state"]
        ):
            raise RuntimeError(
                f"address sequence {row['customer_id']} before order does not "
                "ship to the pre-change profile"
            )
        if (
            row["after_ship_zip"] != row["after_zip_code_prefix"]
            or row["after_ship_city"] != row["after_city"]
            or row["after_ship_state"] != row["after_state"]
        ):
            raise RuntimeError(
                f"address sequence {row['customer_id']} after order does not "
                "ship to the post-change profile"
            )
        if (
            row["before_ship_zip"] == row["after_ship_zip"]
            and row["before_ship_city"] == row["after_ship_city"]
            and row["before_ship_state"] == row["after_ship_state"]
        ):
            raise RuntimeError(
                f"address sequence {row['customer_id']} before and after "
                "orders shipped to the same city"
            )


def _sequence_count(conn: Connection, run_id: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*)
            FROM simulator_control.address_sequences
            WHERE run_id = %s
            """,
            (run_id,),
        )
        return int(cur.fetchone()[0])


def _due_change_rows(
    conn: Connection,
    run_id: str,
    sim_date: date,
) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM simulator_control.address_sequences
            WHERE run_id = %s
              AND change_date = %s
              AND after_order_id IS NULL
            ORDER BY customer_id
            """,
            (run_id, sim_date),
        )
        return list(cur.fetchall())


def _has_open_reservation(
    conn: Connection,
    run_id: str,
    customer_id: str,
    not_before: date,
) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1
            FROM simulator_control.reserved_repeats
            WHERE run_id = %s
              AND customer_id = %s
              AND not_before_date = %s
              AND fulfilled_order_id IS NULL
            """,
            (run_id, customer_id, not_before),
        )
        return cur.fetchone() is not None

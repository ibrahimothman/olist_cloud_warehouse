"""Reserved existing-customer orders. Uses the normal daily order budget."""

from __future__ import annotations

from datetime import date

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.clock import next_sim_date, technical_datetime


def reserved_customer_ids(conn: Connection, run_id: str) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM simulator_control.reserved_repeats
            WHERE run_id = %s
              AND fulfilled_order_id IS NULL
            """,
            (run_id,),
        )
        return {row[0] for row in cur.fetchall()}


def reserve_repeat(
    conn: Connection,
    *,
    run_id: str,
    customer_id: str,
    sim_date: date,
    fulfill_on: date | None = None,
) -> date:
    if fulfill_on is None:
        fulfill_on = next_sim_date(sim_date)
    if fulfill_on is None:
        raise RuntimeError(
            f"cannot reserve a later order for {customer_id} on "
            f"{sim_date.isoformat()}: no remaining simulated day"
        )
    if fulfill_on < sim_date:
        raise RuntimeError(
            f"reserved repeat for {customer_id} cannot be due before "
            f"{sim_date.isoformat()}"
        )
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO simulator_control.reserved_repeats (
                run_id, customer_id, not_before_date, created_at
            )
            VALUES (%s, %s, %s, %s)
            """,
            (run_id, customer_id, fulfill_on, technical_datetime(sim_date)),
        )
    return fulfill_on


def due_reserved_customers(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> list:
    from source_simulator.public.orders import ActiveCustomer

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT c.customer_id, c.zip_code_prefix, c.city, c.state
            FROM simulator_control.reserved_repeats r
            JOIN ops_olist.customers c ON c.customer_id = r.customer_id
            WHERE r.run_id = %s
              AND r.fulfilled_order_id IS NULL
              AND r.not_before_date <= %s
              AND c.is_deleted = false
            ORDER BY c.customer_id
            """,
            (run_id, sim_date),
        )
        rows = cur.fetchall()
    missing = _due_unfulfilled_ids(conn, run_id, sim_date) - {
        row["customer_id"] for row in rows
    }
    if missing:
        raise RuntimeError(
            f"reserved repeat target unavailable on {sim_date.isoformat()}: "
            f"{sorted(missing)[0]}"
        )
    return [
        ActiveCustomer(
            customer_id=row["customer_id"],
            zip_code_prefix=row["zip_code_prefix"],
            city=row["city"],
            state=row["state"],
        )
        for row in rows
    ]


def fulfill_reserved_repeat(
    conn: Connection,
    *,
    run_id: str,
    customer_id: str,
    order_id: str,
    sim_date: date,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE simulator_control.reserved_repeats
            SET fulfilled_order_id = %s,
                fulfilled_date = %s
            WHERE run_id = %s
              AND customer_id = %s
              AND not_before_date <= %s
              AND fulfilled_order_id IS NULL
            """,
            (order_id, sim_date, run_id, customer_id, sim_date),
        )
        if cur.rowcount != 1:
            raise RuntimeError(
                f"reserved repeat for {customer_id} was not open on "
                f"{sim_date.isoformat()}"
            )


def validate_due_reservations_fulfilled(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT r.customer_id, r.fulfilled_order_id, r.fulfilled_date,
                   o.customer_id AS order_customer_id,
                   o.shipping_zip_code_prefix,
                   o.shipping_city,
                   o.shipping_state,
                   c.zip_code_prefix,
                   c.city,
                   c.state
            FROM simulator_control.reserved_repeats r
            LEFT JOIN ops_olist.orders o ON o.order_id = r.fulfilled_order_id
            LEFT JOIN ops_olist.customers c ON c.customer_id = r.customer_id
            WHERE r.run_id = %s
              AND r.not_before_date <= %s
            """,
            (run_id, sim_date),
        )
        rows = cur.fetchall()
    for row in rows:
        if row["fulfilled_order_id"] is None:
            raise RuntimeError(
                f"reserved repeat for {row['customer_id']} was not fulfilled "
                f"by {sim_date.isoformat()}"
            )
        if row["order_customer_id"] != row["customer_id"]:
            raise RuntimeError(
                f"reserved repeat for {row['customer_id']} fulfilled onto "
                "the wrong order"
            )
        if row["fulfilled_date"] != sim_date:
            continue
        if (
            row["shipping_zip_code_prefix"] != row["zip_code_prefix"]
            or row["shipping_city"] != row["city"]
            or row["shipping_state"] != row["state"]
        ):
            raise RuntimeError(
                f"reserved repeat for {row['customer_id']} did not copy the "
                "current customer address"
            )


def _due_unfulfilled_ids(
    conn: Connection,
    run_id: str,
    sim_date: date,
) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM simulator_control.reserved_repeats
            WHERE run_id = %s
              AND fulfilled_order_id IS NULL
              AND not_before_date <= %s
            """,
            (run_id, sim_date),
        )
        return {row[0] for row in cur.fetchall()}

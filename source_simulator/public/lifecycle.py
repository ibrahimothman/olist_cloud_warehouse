"""Advance generated ops_olist orders one state per simulated day."""

from __future__ import annotations

from datetime import date, datetime
from random import Random

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.clock import business_datetime, technical_datetime
from source_simulator.public.rng import STREAM_LIFECYCLE, stream_rng

HAPPY_PATH = {
    "created": "approved",
    "approved": "invoiced",
    "invoiced": "processing",
    "processing": "shipped",
    "shipped": "delivered",
}

TERMINAL_STATUSES = frozenset({"delivered", "canceled", "unavailable"})

# Frozen early-exit rates, near the observed Olist snapshot shares.
CANCEL_FROM_CREATED = 0.006
UNAVAILABLE_FROM_APPROVED = 0.006

MILESTONE_COLUMN = {
    "approved": "order_approved_at",
    "shipped": "order_delivered_carrier_date",
    "delivered": "order_delivered_customer_date",
}


def is_terminal(status: str) -> bool:
    return status in TERMINAL_STATUSES


def next_status(current: str, rng: Random) -> str:
    if is_terminal(current) or current not in HAPPY_PATH:
        raise ValueError(f"cannot advance status {current!r}")
    if current == "created" and rng.random() < CANCEL_FROM_CREATED:
        return "canceled"
    if current == "approved" and rng.random() < UNAVAILABLE_FROM_APPROVED:
        return "unavailable"
    return HAPPY_PATH[current]


def advance_orders_for_day(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
) -> int:
    orders = _load_eligible_orders(conn, run_id)
    if not orders:
        return 0

    rng = stream_rng(seed_ref, sim_date, STREAM_LIFECYCLE)
    technical = technical_datetime(sim_date)
    advanced = 0

    for order in orders:
        new_status = next_status(order["order_status"], rng)
        event_at = business_datetime(
            sim_date,
            hour=rng.randint(0, 23),
            minute=rng.randint(0, 59),
            second=rng.randint(0, 59),
        )
        _apply_transition(
            conn,
            order_id=order["order_id"],
            new_status=new_status,
            event_at=event_at,
            technical=technical,
        )
        advanced += 1

    return advanced


def _load_eligible_orders(conn: Connection, run_id: str) -> tuple[dict, ...]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT o.order_id, o.order_status
            FROM ops_olist.orders o
            JOIN simulator_control.generated_orders g
              ON g.order_id = o.order_id
            WHERE g.run_id = %s
              AND o.is_deleted = false
              AND o.order_status NOT IN ('delivered', 'canceled', 'unavailable')
            ORDER BY o.order_id
            """,
            (run_id,),
        )
        return tuple(cur.fetchall())


def _apply_transition(
    conn: Connection,
    *,
    order_id: str,
    new_status: str,
    event_at: datetime,
    technical: datetime,
) -> None:
    approved_at = event_at if new_status == "approved" else None
    carrier_at = event_at if new_status == "shipped" else None
    customer_at = event_at if new_status == "delivered" else None
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.orders
            SET order_status = %s,
                order_approved_at = COALESCE(%s, order_approved_at),
                order_delivered_carrier_date = COALESCE(%s, order_delivered_carrier_date),
                order_delivered_customer_date = COALESCE(%s, order_delivered_customer_date),
                updated_at = %s
            WHERE order_id = %s
            """,
            (
                new_status,
                approved_at,
                carrier_at,
                customer_at,
                technical,
                order_id,
            ),
        )

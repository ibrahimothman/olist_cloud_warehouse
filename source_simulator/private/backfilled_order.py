"""Insert an order today whose purchase time belongs to an earlier period."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.private.events import record_anomaly_event
from source_simulator.private.schedule import SCENARIO_BACKFILLED_ORDER
from source_simulator.public.baskets import BasketTemplate
from source_simulator.public.clock import START_DATE, business_datetime, technical_datetime
from source_simulator.public.ids import allocate_id, make_id
from source_simulator.public.orders import (
    ActiveCustomer,
    load_active_customers,
    rebase_datetime,
)
from source_simulator.public.rng import STREAM_ANOMALY, stream_rng

MIN_DAYS_BACK = 30
MAX_DAYS_BACK = 180


def earlier_purchase_time(rng) -> datetime:
    days_back = rng.randint(MIN_DAYS_BACK, MAX_DAYS_BACK)
    purchase_date = START_DATE - timedelta(days=days_back)
    return business_datetime(
        purchase_date,
        hour=rng.randint(0, 23),
        minute=rng.randint(0, 59),
        second=rng.randint(0, 59),
    )


def assert_backfilled_order_preconditions(
    conn: Connection,
    *,
    templates: tuple[BasketTemplate, ...],
) -> None:
    if not templates:
        raise RuntimeError("backfilled order precondition failed: no basket templates")
    customers = load_active_customers(conn)
    if not customers:
        raise RuntimeError(
            "backfilled order precondition failed: no active customer"
        )


def apply_backfilled_order(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    seq: int,
    templates: tuple[BasketTemplate, ...],
) -> str:
    if not templates:
        raise RuntimeError(
            f"backfilled order target unavailable on {sim_date.isoformat()}: "
            "no basket templates"
        )
    customers = _eligible_customers(conn, run_id)
    if not customers:
        raise RuntimeError(
            f"backfilled order target unavailable on {sim_date.isoformat()}: "
            "no eligible customer"
        )

    rng = stream_rng(seed_ref, sim_date, STREAM_ANOMALY)
    customer = rng.choice(customers)
    template = rng.choice(templates)
    purchase = earlier_purchase_time(rng)
    if purchase.date() >= START_DATE or purchase.date() >= sim_date:
        raise RuntimeError("backfilled order purchase time is not earlier")

    order_key, _ = allocate_id(
        "order",
        seed_ref,
        sim_date,
        lambda candidate: _order_exists(conn, candidate),
    )
    estimated = rebase_datetime(
        template.estimated_delivery_date,
        template.purchase_timestamp,
        purchase,
    )
    technical = technical_datetime(sim_date)
    _insert_order(
        conn,
        order_id=order_key,
        customer=customer,
        template=template,
        purchase=purchase,
        estimated=estimated,
        technical=technical,
    )

    event_id = make_id("anomaly", seed_ref, sim_date, seq)
    record_anomaly_event(
        conn,
        event_id=event_id,
        run_id=run_id,
        sim_date=sim_date,
        scenario_code=SCENARIO_BACKFILLED_ORDER,
        entity_type="order",
        entity_id=order_key,
        related_ids={
            "customer_id": customer.customer_id,
            "template_order_id": template.order_id,
            "item_count": len(template.items),
        },
        before_state={"existed": False},
        after_state={
            "order_id": order_key,
            "customer_id": customer.customer_id,
            "order_status": "created",
            "order_purchase_timestamp": purchase.isoformat(),
            "order_estimated_delivery_date": estimated.isoformat(),
            "created_at": technical.isoformat(),
            "updated_at": technical.isoformat(),
        },
    )
    return event_id


def validate_backfilled_order_effects(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    technical = technical_datetime(sim_date)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT event_id, entity_id, related_ids, after_state
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND sim_date = %s
              AND scenario_code = %s
            ORDER BY event_id
            """,
            (run_id, sim_date, SCENARIO_BACKFILLED_ORDER),
        )
        events = cur.fetchall()

    for event in events:
        order = _load_order(conn, event["entity_id"])
        items = _load_item_ids(conn, event["entity_id"])
        after = event["after_state"]
        if order["customer_id"] != after["customer_id"]:
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "customer does not match"
            )
        if order["order_purchase_timestamp"].date() >= sim_date:
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "purchase is not earlier than the processing day"
            )
        if order["order_purchase_timestamp"].date() >= START_DATE:
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "purchase is not in the pre-simulation period"
            )
        if order["created_at"] != technical or order["updated_at"] != technical:
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "technical timestamps are not the processing day"
            )
        if order["order_status"] != "created":
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "status is not created"
            )
        expected_items = int(event["related_ids"]["item_count"])
        if items != list(range(1, expected_items + 1)):
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "item ids are not contiguous from 1"
            )
        if _in_generated_orders(conn, event["entity_id"]):
            raise RuntimeError(
                f"backfilled order postcondition failed: {event['event_id']} "
                "was written to generated_orders"
            )


def _eligible_customers(conn: Connection, run_id: str) -> tuple[ActiveCustomer, ...]:
    customers = load_active_customers(conn)
    used = _used_customer_ids(conn, run_id)
    return tuple(
        customer
        for customer in customers
        if customer.customer_id not in used
    )


def _used_customer_ids(conn: Connection, run_id: str) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT entity_id
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND entity_type = 'customer'
            """,
            (run_id,),
        )
        return {row[0] for row in cur.fetchall()}


def _order_exists(conn: Connection, order_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM ops_olist.orders WHERE order_id = %s",
            (order_id,),
        )
        return cur.fetchone() is not None


def _in_generated_orders(conn: Connection, order_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM simulator_control.generated_orders WHERE order_id = %s",
            (order_id,),
        )
        return cur.fetchone() is not None


def _load_order(conn: Connection, order_id: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT order_id, customer_id, order_status, order_purchase_timestamp,
                   created_at, updated_at
            FROM ops_olist.orders
            WHERE order_id = %s
            """,
            (order_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(f"order {order_id} not found")
    return row


def _load_item_ids(conn: Connection, order_id: str) -> list[int]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_item_id
            FROM ops_olist.order_items
            WHERE order_id = %s
            ORDER BY order_item_id
            """,
            (order_id,),
        )
        return [row[0] for row in cur.fetchall()]


def _insert_order(
    conn: Connection,
    *,
    order_id: str,
    customer: ActiveCustomer,
    template: BasketTemplate,
    purchase,
    estimated,
    technical,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO ops_olist.orders (
                order_id,
                customer_id,
                order_status,
                shipping_zip_code_prefix,
                shipping_city,
                shipping_state,
                order_purchase_timestamp,
                order_approved_at,
                order_delivered_carrier_date,
                order_delivered_customer_date,
                order_estimated_delivery_date,
                is_deleted,
                deleted_at,
                created_at,
                updated_at
            )
            VALUES (
                %s, %s, 'created', %s, %s, %s,
                %s, NULL, NULL, NULL, %s,
                false, NULL, %s, %s
            )
            """,
            (
                order_id,
                customer.customer_id,
                customer.zip_code_prefix,
                customer.city,
                customer.state,
                purchase,
                estimated,
                technical,
                technical,
            ),
        )
        cur.executemany(
            """
            INSERT INTO ops_olist.order_items (
                order_id,
                order_item_id,
                product_id,
                seller_id,
                shipping_limit_date,
                price,
                freight_value,
                is_deleted,
                deleted_at,
                created_at,
                updated_at
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                false, NULL, %s, %s
            )
            """,
            [
                (
                    order_id,
                    item.order_item_id,
                    item.product_id,
                    item.seller_id,
                    rebase_datetime(
                        item.shipping_limit_date,
                        template.purchase_timestamp,
                        purchase,
                    ),
                    item.price,
                    item.freight_value,
                    technical,
                    technical,
                )
                for item in template.items
            ],
        )

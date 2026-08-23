"""Backdated customer address change. Effective time is before the processing day."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from random import Random

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.private.events import record_anomaly_event
from source_simulator.private.schedule import SCENARIO_BACKDATED_ADDRESS
from source_simulator.public.clock import next_sim_date, technical_datetime
from source_simulator.public.customers import pick_different_location, _update_address
from source_simulator.public.ids import make_id
from source_simulator.public.orders import ActiveCustomer
from source_simulator.public.repeats import reserve_repeat
from source_simulator.public.rng import STREAM_BACKDATED, stream_rng

# order_id, purchased_at, shipping zip/city/state
Purchase = tuple[str, datetime, str, str, str]


def purchases_matching_profile(
    purchases: tuple[Purchase, ...],
    zip_code_prefix: str,
    city: str,
    state: str,
) -> tuple[Purchase, ...]:
    return tuple(
        purchase
        for purchase in purchases
        if (
            purchase[2] == zip_code_prefix
            and purchase[3] == city
            and purchase[4] == state
        )
    )


def choose_effective_at(
    purchases: tuple[datetime, ...],
    rng: Random,
) -> datetime:
    ordered = tuple(sorted(_as_naive(value) for value in purchases))
    gaps = [
        (earlier, later)
        for earlier, later in zip(ordered, ordered[1:])
        if later > earlier
    ]
    if not gaps:
        raise RuntimeError("no purchase gap for a backdated effective time")
    earlier, later = rng.choice(gaps)
    span = (later - earlier).total_seconds()
    offset = span * (0.1 + 0.8 * rng.random())
    effective = earlier + timedelta(seconds=offset)
    if not (earlier < effective < later):
        raise RuntimeError("backdated effective time is not between purchases")
    return effective


def assert_backdated_address_preconditions(
    conn: Connection,
    sim_date: date,
    *,
    run_id: str | None = None,
) -> None:
    if next_sim_date(sim_date) is None:
        raise RuntimeError(
            f"backdated address precondition failed on {sim_date.isoformat()}: "
            "no later day for a reserved repeat"
        )
    eligible = _load_eligible_customers(conn, sim_date=sim_date, run_id=run_id)
    if not eligible:
        raise RuntimeError(
            f"backdated address precondition failed on {sim_date.isoformat()}: "
            "no customer with profile-matching orders on both sides of "
            "a possible effective time"
        )
    locations = {
        (customer.zip_code_prefix, customer.city, customer.state)
        for customer in eligible
    }
    if len(locations) < 2:
        raise RuntimeError(
            f"backdated address precondition failed on {sim_date.isoformat()}: "
            "no alternative location tuple"
        )


def apply_backdated_address(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    seq: int,
) -> str:
    customers = _load_eligible_customers(conn, sim_date=sim_date, run_id=run_id)
    if not customers:
        raise RuntimeError(
            f"backdated address target unavailable on {sim_date.isoformat()}"
        )

    rng = stream_rng(seed_ref, sim_date, STREAM_BACKDATED)
    customer = rng.choice(customers)
    purchases = purchases_matching_profile(
        _load_prior_purchases(conn, customer.customer_id, sim_date),
        customer.zip_code_prefix,
        customer.city,
        customer.state,
    )
    effective_at = choose_effective_at(tuple(row[1] for row in purchases), rng)
    if effective_at.date() >= sim_date:
        raise RuntimeError("backdated address effective time is not earlier")

    before_ids, contested_ids = _split_orders(purchases, effective_at)
    if not before_ids or not contested_ids:
        raise RuntimeError(
            f"backdated address target {customer.customer_id} does not "
            "bracket the effective time with profile-matching orders"
        )

    zip_code_prefix, city, state = pick_different_location(
        rng,
        customer,
        customers,
    )
    before = _load_customer_row(conn, customer.customer_id)
    technical = technical_datetime(sim_date)

    _update_address(
        conn,
        customer_id=customer.customer_id,
        zip_code_prefix=zip_code_prefix,
        city=city,
        state=state,
        address_effective_at=effective_at,
        technical=technical,
    )

    fulfill_on = reserve_repeat(
        conn,
        run_id=run_id,
        customer_id=customer.customer_id,
        sim_date=sim_date,
    )
    after = _load_customer_row(conn, customer.customer_id)
    event_id = make_id("anomaly", seed_ref, sim_date, seq)
    record_anomaly_event(
        conn,
        event_id=event_id,
        run_id=run_id,
        sim_date=sim_date,
        scenario_code=SCENARIO_BACKDATED_ADDRESS,
        entity_type="customer",
        entity_id=customer.customer_id,
        related_ids={
            "before_order_ids": before_ids,
            "contested_order_ids": contested_ids,
            "reserved_repeat_date": fulfill_on.isoformat(),
        },
        before_state=_customer_state(before),
        after_state=_customer_state(after),
    )
    return event_id


def validate_backdated_address_effects(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    technical = technical_datetime(sim_date)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT event_id, entity_id, before_state, after_state, related_ids
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND sim_date = %s
              AND scenario_code = %s
            ORDER BY event_id
            """,
            (run_id, sim_date, SCENARIO_BACKDATED_ADDRESS),
        )
        events = cur.fetchall()

    for event in events:
        customer = _load_customer_row(conn, event["entity_id"])
        after = event["after_state"]
        if (
            customer["zip_code_prefix"] != after["zip_code_prefix"]
            or customer["city"] != after["city"]
            or customer["state"] != after["state"]
        ):
            raise RuntimeError(
                f"backdated address postcondition failed: {event['event_id']} "
                "location does not match after_state"
            )
        if customer["address_effective_at"].date() >= sim_date:
            raise RuntimeError(
                f"backdated address postcondition failed: {event['event_id']} "
                "effective time is not earlier than the processing day"
            )
        if customer["updated_at"] != technical:
            raise RuntimeError(
                f"backdated address postcondition failed: {event['event_id']} "
                "updated_at is not the processing-day technical time"
            )
        effective_at = customer["address_effective_at"]
        before = event["before_state"]
        purchases = purchases_matching_profile(
            _load_prior_purchases(conn, event["entity_id"], sim_date),
            before["zip_code_prefix"],
            before["city"],
            before["state"],
        )
        before_ids, contested_ids = _split_orders(purchases, effective_at)
        if not before_ids or not contested_ids:
            raise RuntimeError(
                f"backdated address postcondition failed: {event['event_id']} "
                "missing profile-matching orders on both sides of the "
                "effective time"
            )
        related = event["related_ids"]
        if (
            related.get("before_order_ids") != before_ids
            or related.get("contested_order_ids") != contested_ids
        ):
            raise RuntimeError(
                f"backdated address postcondition failed: {event['event_id']} "
                "related order ids do not match the source"
            )
        _assert_reservation_open(
            conn,
            run_id=run_id,
            customer_id=event["entity_id"],
            fulfill_on=date.fromisoformat(related["reserved_repeat_date"]),
        )


def _load_eligible_customers(
    conn: Connection,
    *,
    sim_date: date,
    run_id: str | None,
) -> tuple[ActiveCustomer, ...]:
    sql = """
        SELECT c.customer_id, c.zip_code_prefix, c.city, c.state
        FROM ops_olist.customers c
        WHERE c.is_deleted = false
          AND c.address_effective_at::date IS DISTINCT FROM %s
          AND c.updated_at < %s
          AND EXISTS (
              SELECT 1
              FROM ops_olist.orders earlier
              JOIN ops_olist.orders later
                ON later.customer_id = earlier.customer_id
               AND later.order_purchase_timestamp > earlier.order_purchase_timestamp
              WHERE earlier.customer_id = c.customer_id
                AND earlier.order_purchase_timestamp::date < %s
                AND later.order_purchase_timestamp::date < %s
                AND earlier.shipping_zip_code_prefix = c.zip_code_prefix
                AND earlier.shipping_city = c.city
                AND earlier.shipping_state = c.state
                AND later.shipping_zip_code_prefix = c.zip_code_prefix
                AND later.shipping_city = c.city
                AND later.shipping_state = c.state
          )
    """
    params: list = [sim_date, technical_datetime(sim_date), sim_date, sim_date]
    if run_id is not None:
        sql += """
          AND c.customer_id NOT IN (
              SELECT entity_id
              FROM simulator_control.anomaly_events
              WHERE run_id = %s
                AND entity_type = 'customer'
              UNION
              SELECT customer_id
              FROM simulator_control.reserved_repeats
              WHERE run_id = %s
              UNION
              SELECT customer_id
              FROM simulator_control.address_sequences
              WHERE run_id = %s
          )
        """
        params.extend([run_id, run_id, run_id])
    sql += " ORDER BY c.customer_id"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return tuple(
            ActiveCustomer(
                customer_id=row["customer_id"],
                zip_code_prefix=row["zip_code_prefix"],
                city=row["city"],
                state=row["state"],
            )
            for row in cur.fetchall()
        )


def _load_prior_purchases(
    conn: Connection,
    customer_id: str,
    sim_date: date,
) -> tuple[Purchase, ...]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_id, order_purchase_timestamp,
                   shipping_zip_code_prefix, shipping_city, shipping_state
            FROM ops_olist.orders
            WHERE customer_id = %s
              AND order_purchase_timestamp::date < %s
            ORDER BY order_purchase_timestamp, order_id
            """,
            (customer_id, sim_date),
        )
        return tuple(
            (row[0], row[1], row[2], row[3], row[4]) for row in cur.fetchall()
        )


def _split_orders(
    purchases: tuple[Purchase, ...],
    effective_at: datetime,
) -> tuple[list[str], list[str]]:
    effective_at = _as_naive(effective_at)
    before_ids: list[str] = []
    contested_ids: list[str] = []
    for order_id, purchased_at, *_rest in purchases:
        purchased_at = _as_naive(purchased_at)
        if purchased_at < effective_at:
            before_ids.append(order_id)
        else:
            contested_ids.append(order_id)
    return before_ids, contested_ids


def _assert_reservation_open(
    conn: Connection,
    *,
    run_id: str,
    customer_id: str,
    fulfill_on: date,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT not_before_date, fulfilled_order_id
            FROM simulator_control.reserved_repeats
            WHERE run_id = %s
              AND customer_id = %s
            """,
            (run_id, customer_id),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(
            f"backdated address postcondition failed: no reserved repeat for "
            f"{customer_id}"
        )
    if row[0] != fulfill_on or row[1] is not None:
        raise RuntimeError(
            f"backdated address postcondition failed: reserved repeat for "
            f"{customer_id} is not waiting for {fulfill_on.isoformat()}"
        )


def _load_customer_row(conn: Connection, customer_id: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id, email, zip_code_prefix, city, state,
                   address_effective_at, updated_at, is_deleted
            FROM ops_olist.customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(f"customer {customer_id} not found")
    return row


def _customer_state(row: dict) -> dict:
    return {
        "zip_code_prefix": row["zip_code_prefix"],
        "city": row["city"],
        "state": row["state"],
        "address_effective_at": row["address_effective_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
        "email": row["email"],
    }


def _as_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.replace(tzinfo=None)

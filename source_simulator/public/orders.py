"""Create new ops_olist orders, mostly on newly created customers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from random import Random

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.baskets import BasketTemplate
from source_simulator.public.clock import business_datetime, technical_datetime
from source_simulator.public.ids import allocate_id, synthetic_email
from source_simulator.public.repeats import (
    due_reserved_customers,
    fulfill_reserved_repeat,
)
from source_simulator.public.rng import (
    STREAM_BASKET,
    STREAM_CLOCK,
    STREAM_CUSTOMER_PICK,
    STREAM_NEW_CUSTOMER,
    STREAM_ORDER_COUNT,
    stream_rng,
)

MIN_DAILY_ORDERS = 40
MAX_DAILY_ORDERS = 60
NEW_CUSTOMER_PROBABILITY = 0.95
DEFAULT_ESTIMATE_LAG = timedelta(days=10)


@dataclass(frozen=True)
class ActiveCustomer:
    customer_id: str
    zip_code_prefix: str
    city: str
    state: str


def daily_order_count(rng: Random) -> int:
    return rng.randint(MIN_DAILY_ORDERS, MAX_DAILY_ORDERS)


def should_create_new_customer(rng: Random) -> bool:
    return rng.random() < NEW_CUSTOMER_PROBABILITY


def rebase_datetime(
    original_event: datetime | None,
    original_purchase: datetime,
    new_purchase: datetime,
    *,
    default_lag: timedelta = DEFAULT_ESTIMATE_LAG,
) -> datetime:
    new_purchase = _as_naive(new_purchase)
    if original_event is None:
        return new_purchase + default_lag
    offset = _as_naive(original_event) - _as_naive(original_purchase)
    return new_purchase + offset


def _as_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.replace(tzinfo=None)


def load_active_customers(conn: Connection) -> tuple[ActiveCustomer, ...]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id, zip_code_prefix, city, state
            FROM ops_olist.customers
            WHERE is_deleted = false
            ORDER BY customer_id
            """
        )
        return tuple(
            ActiveCustomer(
                customer_id=row["customer_id"],
                zip_code_prefix=row["zip_code_prefix"],
                city=row["city"],
                state=row["state"],
            )
            for row in cur.fetchall()
        )


def _order_exists(conn: Connection, order_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM ops_olist.orders WHERE order_id = %s",
            (order_id,),
        )
        return cur.fetchone() is not None


def _customer_exists(conn: Connection, customer_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM ops_olist.customers WHERE customer_id = %s",
            (customer_id,),
        )
        return cur.fetchone() is not None


def _insert_generated_customer(
    conn: Connection,
    *,
    customer: ActiveCustomer,
    run_id: str,
    sim_date: date,
    address_effective_at: datetime,
    technical: datetime,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO ops_olist.customers (
                customer_id,
                email,
                zip_code_prefix,
                city,
                state,
                address_effective_at,
                is_deleted,
                deleted_at,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, false, NULL, %s, %s)
            """,
            (
                customer.customer_id,
                synthetic_email(customer.customer_id),
                customer.zip_code_prefix,
                customer.city,
                customer.state,
                address_effective_at,
                technical,
                technical,
            ),
        )
        cur.execute(
            """
            INSERT INTO simulator_control.generated_customers (
                customer_id, run_id, sim_created_date, created_at
            )
            VALUES (%s, %s, %s, %s)
            """,
            (customer.customer_id, run_id, sim_date, technical),
        )


def create_orders_for_day(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    templates: tuple[BasketTemplate, ...],
    customers: tuple[ActiveCustomer, ...],
) -> int:
    if not templates:
        raise RuntimeError("no basket templates loaded")
    if not customers:
        raise RuntimeError("no active customers loaded")

    count_rng = stream_rng(seed_ref, sim_date, STREAM_ORDER_COUNT)
    new_customer_rng = stream_rng(seed_ref, sim_date, STREAM_NEW_CUSTOMER)
    customer_rng = stream_rng(seed_ref, sim_date, STREAM_CUSTOMER_PICK)
    basket_rng = stream_rng(seed_ref, sim_date, STREAM_BASKET)
    clock_rng = stream_rng(seed_ref, sim_date, STREAM_CLOCK)

    planned = daily_order_count(count_rng)
    created = 0
    order_seq = 0
    customer_seq = 0
    active = list(customers)
    from source_simulator.public.product_sequences import (
        choose_template_for_product,
        due_product_ids,
    )

    reserved = due_reserved_customers(conn, run_id=run_id, sim_date=sim_date)
    required_products = due_product_ids(conn, run_id=run_id, sim_date=sim_date)
    technical = technical_datetime(sim_date)

    while created < planned:
        order_key, order_seq = allocate_id(
            "order",
            seed_ref,
            sim_date,
            lambda candidate: _order_exists(conn, candidate),
            start_seq=order_seq,
        )
        order_seq += 1
        required_product = required_products.pop(0) if required_products else None
        if required_product is not None:
            template = choose_template_for_product(
                basket_rng,
                templates,
                required_product,
            )
        else:
            template = basket_rng.choice(templates)
        purchase = business_datetime(
            sim_date,
            hour=clock_rng.randint(0, 23),
            minute=clock_rng.randint(0, 59),
            second=clock_rng.randint(0, 59),
        )

        reserved_customer = reserved.pop(0) if reserved else None
        if reserved_customer is not None:
            customer = reserved_customer
        elif should_create_new_customer(new_customer_rng):
            location = new_customer_rng.choice(customers)
            customer_key, customer_seq = allocate_id(
                "customer",
                seed_ref,
                sim_date,
                lambda candidate: _customer_exists(conn, candidate),
                start_seq=customer_seq,
            )
            customer_seq += 1
            customer = ActiveCustomer(
                customer_id=customer_key,
                zip_code_prefix=location.zip_code_prefix,
                city=location.city,
                state=location.state,
            )
            _insert_generated_customer(
                conn,
                customer=customer,
                run_id=run_id,
                sim_date=sim_date,
                address_effective_at=purchase,
                technical=technical,
            )
            active.append(customer)
        else:
            customer = customer_rng.choice(active)
        estimated = rebase_datetime(
            template.estimated_delivery_date,
            template.purchase_timestamp,
            purchase,
        )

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
                    order_key,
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
                        order_key,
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
            cur.execute(
                """
                INSERT INTO simulator_control.generated_orders (
                    order_id, run_id, customer_id, sim_created_date, created_at
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (order_key, run_id, customer.customer_id, sim_date, technical),
            )
        if reserved_customer is not None:
            fulfill_reserved_repeat(
                conn,
                run_id=run_id,
                customer_id=customer.customer_id,
                order_id=order_key,
                sim_date=sim_date,
            )
        created += 1

    if reserved:
        raise RuntimeError(
            f"reserved repeats exceeded the daily order plan on "
            f"{sim_date.isoformat()}"
        )
    if required_products:
        raise RuntimeError(
            f"required product sales exceeded the daily order plan on "
            f"{sim_date.isoformat()}"
        )
    return created

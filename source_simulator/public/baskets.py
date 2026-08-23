"""Historical order baskets used as templates for new simulated orders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.clock import BASELINE_LOADED_AT, START_DATE

INVALID_SHIPPING_LIMIT_ON_OR_AFTER = datetime(2020, 1, 1)


@dataclass(frozen=True)
class BasketItem:
    order_item_id: int
    product_id: str
    seller_id: str
    price: Decimal
    freight_value: Decimal
    shipping_limit_date: datetime


@dataclass(frozen=True)
class BasketTemplate:
    order_id: str
    purchase_timestamp: datetime
    estimated_delivery_date: datetime | None
    items: tuple[BasketItem, ...]


def templates_containing(
    templates: tuple[BasketTemplate, ...],
    product_id: str,
) -> tuple[BasketTemplate, ...]:
    return tuple(
        template
        for template in templates
        if any(item.product_id == product_id for item in template.items)
    )


def has_invalid_shipping_limit(items: tuple[BasketItem, ...]) -> bool:
    return any(
        item.shipping_limit_date >= INVALID_SHIPPING_LIMIT_ON_OR_AFTER
        for item in items
    )


def load_basket_templates(conn: Connection) -> tuple[BasketTemplate, ...]:
    """Day 0 historical baskets. Later inserts are never templates."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT
                o.order_id,
                o.order_purchase_timestamp,
                o.order_estimated_delivery_date,
                i.order_item_id,
                i.product_id,
                i.seller_id,
                i.price,
                i.freight_value,
                i.shipping_limit_date
            FROM ops_olist.orders o
            JOIN ops_olist.order_items i
              ON i.order_id = o.order_id
            WHERE o.created_at = %s
              AND o.order_purchase_timestamp < %s
            AND NOT EXISTS (
                SELECT 1
                FROM ops_olist.order_items invalid
                WHERE invalid.order_id = o.order_id
                  AND invalid.shipping_limit_date >= %s
            )
            ORDER BY o.order_id, i.order_item_id
            """,
            (
                BASELINE_LOADED_AT,
                START_DATE,
                INVALID_SHIPPING_LIMIT_ON_OR_AFTER,
            ),
        )
        rows = cur.fetchall()

    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["order_id"], []).append(row)

    templates: list[BasketTemplate] = []
    for order_id, order_rows in grouped.items():
        items = tuple(
            BasketItem(
                order_item_id=row["order_item_id"],
                product_id=row["product_id"],
                seller_id=row["seller_id"],
                price=row["price"],
                freight_value=row["freight_value"],
                shipping_limit_date=row["shipping_limit_date"],
            )
            for row in order_rows
        )
        if not items or has_invalid_shipping_limit(items):
            continue
        first = order_rows[0]
        templates.append(
            BasketTemplate(
                order_id=order_id,
                purchase_timestamp=first["order_purchase_timestamp"],
                estimated_delivery_date=first["order_estimated_delivery_date"],
                items=items,
            )
        )
    return tuple(templates)

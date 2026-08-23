"""Guaranteed product-category SCD sequences. Uses existing daily orders."""

from __future__ import annotations

from datetime import date
from random import Random

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.public.baskets import (
    INVALID_SHIPPING_LIMIT_ON_OR_AFTER,
    BasketTemplate,
    templates_containing,
)
from source_simulator.public.clock import (
    BASELINE_LOADED_AT,
    START_DATE,
    simulated_dates,
    technical_datetime,
)
from source_simulator.public.planning import after_fact_date, plan_sequence_dates
from source_simulator.public.rng import STREAM_PRODUCT_SEQUENCE, schedule_rng

PRODUCT_SEQUENCE_COUNT = 8
HIGH_VOLUME_COUNT = 1
HIGH_VOLUME_MIN_ITEMS = 50
LONG_TAIL_MAX_ITEMS = 5


def pick_different_category(
    rng: Random,
    current: str,
    categories: tuple[str, ...],
) -> str:
    alternatives = [category for category in categories if category != current]
    if not alternatives:
        raise RuntimeError("no alternative product category available")
    return rng.choice(alternatives)


def choose_sequence_products(
    rng: Random,
    candidates: list[dict],
    *,
    count: int = PRODUCT_SEQUENCE_COUNT,
    high_volume_count: int = HIGH_VOLUME_COUNT,
) -> list[dict]:
    """Pick a volume mix: one head SKU so Type 1 is visible, long-tail for the rest."""
    if high_volume_count < 1 or high_volume_count >= count:
        raise ValueError("need at least one high-volume product and one long-tail product")
    high = [
        row
        for row in candidates
        if row["lifetime_items"] >= HIGH_VOLUME_MIN_ITEMS
    ]
    long_tail = [
        row
        for row in candidates
        if row["lifetime_items"] <= LONG_TAIL_MAX_ITEMS
    ]
    tail_count = count - high_volume_count
    if len(high) < high_volume_count:
        raise RuntimeError("not enough high-volume products for category sequences")
    if len(long_tail) < tail_count:
        raise RuntimeError("not enough long-tail products for category sequences")
    chosen = rng.sample(high, high_volume_count) + rng.sample(long_tail, tail_count)
    rng.shuffle(chosen)
    return chosen


def due_product_ids(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT product_id
            FROM simulator_control.product_sequences
            WHERE run_id = %s
              AND (
                  (before_date = %s AND before_order_id IS NULL)
                  OR (change_date + 1 = %s AND after_order_id IS NULL)
              )
            ORDER BY product_id
            """,
            (run_id, sim_date, sim_date),
        )
        return [row[0] for row in cur.fetchall()]


def choose_template_for_product(
    rng: Random,
    templates: tuple[BasketTemplate, ...],
    product_id: str,
) -> BasketTemplate:
    matching = templates_containing(templates, product_id)
    if not matching:
        raise RuntimeError(
            f"no basket template contains product {product_id}"
        )
    return rng.choice(matching)


def ensure_product_sequences(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
) -> int:
    existing = _sequence_count(conn, run_id)
    if existing:
        return existing

    candidates = _load_candidate_products(conn)
    if len(candidates) < PRODUCT_SEQUENCE_COUNT:
        raise RuntimeError("not enough templated products for category sequences")
    categories = _load_categories(conn)
    if len(categories) < 2:
        raise RuntimeError("not enough product categories for reclassification")

    rng = schedule_rng(seed_ref, STREAM_PRODUCT_SEQUENCE)
    pairs = plan_sequence_dates(
        rng,
        simulated_dates(),
        count=PRODUCT_SEQUENCE_COUNT,
    )
    chosen = choose_sequence_products(rng, candidates)
    created = technical_datetime(START_DATE)
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO simulator_control.product_sequences (
                run_id, product_id, before_date, change_date,
                before_category, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    run_id,
                    row["product_id"],
                    before_date,
                    change_date,
                    row["product_category_name"],
                    created,
                )
                for row, (before_date, change_date) in zip(chosen, pairs)
            ],
        )
    return PRODUCT_SEQUENCE_COUNT


def apply_due_product_changes(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
) -> int:
    due = _due_change_rows(conn, run_id, sim_date)
    if not due:
        return 0
    categories = _load_categories(conn)
    rng = schedule_rng(f"{seed_ref}|{sim_date.isoformat()}", STREAM_PRODUCT_SEQUENCE)
    technical = technical_datetime(sim_date)
    for row in due:
        new_category = pick_different_category(
            rng,
            row["before_category"],
            categories,
        )
        _update_category(
            conn,
            product_id=row["product_id"],
            category=new_category,
            technical=technical,
        )
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE simulator_control.product_sequences
                SET after_category = %s
                WHERE run_id = %s
                  AND product_id = %s
                """,
                (new_category, run_id, row["product_id"]),
            )
    return len(due)


def record_product_fulfillment(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE simulator_control.product_sequences AS seq
            SET before_order_id = sale.order_id
            FROM (
                SELECT DISTINCT ON (i.product_id)
                    i.product_id,
                    g.order_id
                FROM simulator_control.generated_orders g
                JOIN ops_olist.order_items i ON i.order_id = g.order_id
                WHERE g.run_id = %s
                  AND g.sim_created_date = %s
                ORDER BY i.product_id, g.order_id
            ) AS sale
            WHERE seq.run_id = %s
              AND seq.product_id = sale.product_id
              AND seq.before_date = %s
              AND seq.before_order_id IS NULL
            """,
            (run_id, sim_date, run_id, sim_date),
        )
        cur.execute(
            """
            UPDATE simulator_control.product_sequences AS seq
            SET after_order_id = sale.order_id
            FROM (
                SELECT DISTINCT ON (i.product_id)
                    i.product_id,
                    g.order_id
                FROM simulator_control.generated_orders g
                JOIN ops_olist.order_items i ON i.order_id = g.order_id
                WHERE g.run_id = %s
                  AND g.sim_created_date = %s
                ORDER BY i.product_id, g.order_id
            ) AS sale
            WHERE seq.run_id = %s
              AND seq.product_id = sale.product_id
              AND seq.change_date + 1 = %s
              AND seq.after_order_id IS NULL
            """,
            (run_id, sim_date, run_id, sim_date),
        )


def validate_product_sequences(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT seq.product_id, seq.before_date, seq.change_date,
                   seq.before_category, seq.after_category,
                   seq.before_order_id, seq.after_order_id,
                   p.product_category_name, p.updated_at
            FROM simulator_control.product_sequences seq
            JOIN ops_olist.products p ON p.product_id = seq.product_id
            WHERE seq.run_id = %s
              AND (
                  seq.before_date <= %s
                  OR seq.change_date <= %s
              )
            ORDER BY seq.product_id
            """,
            (run_id, sim_date, sim_date),
        )
        rows = cur.fetchall()
    technical = technical_datetime(sim_date)
    for row in rows:
        if row["before_date"] <= sim_date and row["before_order_id"] is None:
            raise RuntimeError(
                f"product sequence {row['product_id']} missing a generated "
                f"sale before the category change on {sim_date.isoformat()}"
            )
        if (
            after_fact_date(row["change_date"]) <= sim_date
            and row["after_order_id"] is None
        ):
            raise RuntimeError(
                f"product sequence {row['product_id']} missing a generated "
                f"sale after the category change on {sim_date.isoformat()}"
            )
        if row["change_date"] > sim_date:
            continue
        if row["after_category"] is None:
            raise RuntimeError(
                f"product sequence {row['product_id']} has no after category"
            )
        if row["after_category"] == row["before_category"]:
            raise RuntimeError(
                f"product sequence {row['product_id']} did not change category"
            )
        if row["product_category_name"] != row["after_category"]:
            raise RuntimeError(
                f"product sequence {row['product_id']} catalog does not match "
                "the planned after category"
            )
        if row["change_date"] == sim_date and row["updated_at"] != technical:
            raise RuntimeError(
                f"product sequence {row['product_id']} updated_at is not the "
                "processing-day technical time"
            )
        if row["before_order_id"] is not None and not _item_has_product(
            conn, row["before_order_id"], row["product_id"]
        ):
            raise RuntimeError(
                f"product sequence {row['product_id']} before order does not "
                "contain the product"
            )
        if row["after_order_id"] is not None and not _item_has_product(
            conn, row["after_order_id"], row["product_id"]
        ):
            raise RuntimeError(
                f"product sequence {row['product_id']} after order does not "
                "contain the product"
            )


def _sequence_count(conn: Connection, run_id: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*)
            FROM simulator_control.product_sequences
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
            SELECT product_id, before_category
            FROM simulator_control.product_sequences
            WHERE run_id = %s
              AND change_date = %s
              AND after_order_id IS NULL
            ORDER BY product_id
            """,
            (run_id, sim_date),
        )
        return list(cur.fetchall())


def _load_candidate_products(conn: Connection) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            WITH templated AS (
                SELECT p.product_id, p.product_category_name
                FROM ops_olist.products p
                JOIN ops_olist.order_items i ON i.product_id = p.product_id
                JOIN ops_olist.orders o ON o.order_id = i.order_id
                WHERE p.is_deleted = false
                  AND p.product_category_name IS NOT NULL
                  AND btrim(p.product_category_name) <> ''
                  AND o.created_at = %s
                  AND o.order_purchase_timestamp < %s
                  AND NOT EXISTS (
                      SELECT 1
                      FROM ops_olist.order_items invalid
                      WHERE invalid.order_id = o.order_id
                        AND invalid.shipping_limit_date >= %s
                  )
                GROUP BY p.product_id, p.product_category_name
                HAVING count(*) >= 2
            )
            SELECT t.product_id,
                   t.product_category_name,
                   count(*) AS lifetime_items
            FROM templated t
            JOIN ops_olist.order_items i ON i.product_id = t.product_id
            GROUP BY t.product_id, t.product_category_name
            ORDER BY t.product_id
            """,
            (BASELINE_LOADED_AT, START_DATE, INVALID_SHIPPING_LIMIT_ON_OR_AFTER),
        )
        return list(cur.fetchall())


def _load_categories(conn: Connection) -> tuple[str, ...]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT product_category_name
            FROM ops_olist.products
            WHERE product_category_name IS NOT NULL
              AND btrim(product_category_name) <> ''
            ORDER BY product_category_name
            """
        )
        return tuple(row[0] for row in cur.fetchall())


def _update_category(
    conn: Connection,
    *,
    product_id: str,
    category: str,
    technical,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.products
            SET product_category_name = %s,
                updated_at = %s
            WHERE product_id = %s
              AND is_deleted = false
            """,
            (category, technical, product_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError(f"product {product_id} category was not updated")


def _item_has_product(conn: Connection, order_id: str, product_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1
            FROM ops_olist.order_items
            WHERE order_id = %s
              AND product_id = %s
            """,
            (order_id, product_id),
        )
        return cur.fetchone() is not None

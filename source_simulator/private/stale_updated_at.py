"""Correct a customer attribute without advancing updated_at."""

from __future__ import annotations

from datetime import date

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.private.events import record_anomaly_event
from source_simulator.private.schedule import SCENARIO_STALE_UPDATED_AT
from source_simulator.public import technical_datetime
from source_simulator.public.ids import corrected_email, make_id
from source_simulator.public.rng import STREAM_ANOMALY, stream_rng


def assert_stale_updated_at_preconditions(conn: Connection, *, sim_date: date) -> None:
    candidates = _load_candidates(conn, run_id=None, sim_date=sim_date)
    if not candidates:
        raise RuntimeError(
            "stale updated_at precondition failed: no customer to correct"
        )


def apply_stale_updated_at(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    seq: int,
) -> str:
    candidates = _load_candidates(conn, run_id=run_id, sim_date=sim_date)
    if not candidates:
        raise RuntimeError(
            f"stale updated_at target unavailable on {sim_date.isoformat()}"
        )

    rng = stream_rng(seed_ref, sim_date, STREAM_ANOMALY)
    customer = rng.choice(candidates)
    new_email = corrected_email(customer["customer_id"], sim_date)
    if new_email == customer["email"]:
        raise RuntimeError("stale updated_at correction did not change email")

    _update_email_keep_updated_at(
        conn,
        customer_id=customer["customer_id"],
        email=new_email,
    )
    after = _load_customer(conn, customer["customer_id"])
    if after["updated_at"] != customer["updated_at"]:
        raise RuntimeError("stale updated_at correction advanced updated_at")
    if after["address_effective_at"] != customer["address_effective_at"]:
        raise RuntimeError("stale updated_at correction changed address_effective_at")

    event_id = make_id("anomaly", seed_ref, sim_date, seq)
    record_anomaly_event(
        conn,
        event_id=event_id,
        run_id=run_id,
        sim_date=sim_date,
        scenario_code=SCENARIO_STALE_UPDATED_AT,
        entity_type="customer",
        entity_id=customer["customer_id"],
        related_ids={},
        before_state=_customer_state(customer),
        after_state=_customer_state(after),
    )
    return event_id


def validate_stale_updated_at_effects(
    conn: Connection,
    *,
    run_id: str,
    sim_date: date,
) -> None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT event_id, entity_id, before_state, after_state
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
              AND sim_date = %s
              AND scenario_code = %s
            ORDER BY event_id
            """,
            (run_id, sim_date, SCENARIO_STALE_UPDATED_AT),
        )
        events = cur.fetchall()

    for event in events:
        customer = _load_customer(conn, event["entity_id"])
        before = event["before_state"]
        after = event["after_state"]
        if customer["email"] == before["email"] or customer["email"] != after["email"]:
            raise RuntimeError(
                f"stale updated_at postcondition failed: {event['event_id']} "
                "email was not corrected"
            )
        if customer["updated_at"].isoformat() != before["updated_at"]:
            raise RuntimeError(
                f"stale updated_at postcondition failed: {event['event_id']} "
                "updated_at moved"
            )
        if (
            customer["address_effective_at"].isoformat()
            != before["address_effective_at"]
        ):
            raise RuntimeError(
                f"stale updated_at postcondition failed: {event['event_id']} "
                "address_effective_at moved"
            )


def _load_candidates(
    conn: Connection,
    *,
    run_id: str | None,
    sim_date: date,
) -> tuple[dict, ...]:
    sql = """
        SELECT customer_id, email, zip_code_prefix, city, state,
               address_effective_at, updated_at
        FROM ops_olist.customers
        WHERE is_deleted = false
          AND email IS NOT NULL
          AND btrim(email) <> ''
          AND updated_at < %s
    """
    params: list[Any] = [technical_datetime(sim_date)]
    if run_id is not None:
        sql += """
          AND customer_id NOT IN (
              SELECT entity_id
              FROM simulator_control.anomaly_events
              WHERE run_id = %s
                AND entity_type = 'customer'
          )
        """
        params.append(run_id)
    sql += " ORDER BY customer_id"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return tuple(cur.fetchall())


def _load_customer(conn: Connection, customer_id: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id, email, zip_code_prefix, city, state,
                   address_effective_at, updated_at
            FROM ops_olist.customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(f"customer {customer_id} not found")
    return row


def _update_email_keep_updated_at(
    conn: Connection,
    *,
    customer_id: str,
    email: str,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ops_olist.customers
            SET email = %s
            WHERE customer_id = %s
              AND is_deleted = false
            """,
            (email, customer_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError(
                f"stale updated_at update affected {cur.rowcount} rows"
            )


def _customer_state(row: dict) -> dict:
    return {
        "customer_id": row["customer_id"],
        "email": row["email"],
        "address_effective_at": row["address_effective_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
    }

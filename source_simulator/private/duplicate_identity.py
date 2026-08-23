"""New customer_id for an identity already present, signaled by a shared email."""

from __future__ import annotations

from datetime import date

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.private.events import record_anomaly_event
from source_simulator.private.schedule import SCENARIO_DUPLICATE_IDENTITY
from source_simulator.public.clock import business_datetime, technical_datetime
from source_simulator.public.ids import allocate_id, make_id
from source_simulator.public.rng import STREAM_ANOMALY, stream_rng


def assert_duplicate_identity_preconditions(conn: Connection) -> None:
    originals = _load_original_candidates(conn, run_id=None)
    if not originals:
        raise RuntimeError(
            "duplicate identity precondition failed: no original customer with email"
        )


def apply_duplicate_identity(
    conn: Connection,
    *,
    run_id: str,
    seed_ref: str,
    sim_date: date,
    seq: int,
) -> str:
    originals = _load_original_candidates(conn, run_id=run_id)
    if not originals:
        raise RuntimeError(
            f"duplicate identity target unavailable on {sim_date.isoformat()}"
        )

    rng = stream_rng(seed_ref, sim_date, STREAM_ANOMALY)
    original = rng.choice(originals)
    duplicate_id, _ = allocate_id(
        "customer",
        seed_ref,
        sim_date,
        lambda candidate: _customer_exists(conn, candidate),
    )
    if duplicate_id == original["customer_id"]:
        raise RuntimeError("duplicate identity allocated the original customer_id")

    technical = technical_datetime(sim_date)
    address_effective_at = business_datetime(
        sim_date,
        hour=rng.randint(0, 23),
        minute=rng.randint(0, 59),
        second=rng.randint(0, 59),
    )
    _insert_duplicate(
        conn,
        customer_id=duplicate_id,
        email=original["email"],
        zip_code_prefix=original["zip_code_prefix"],
        city=original["city"],
        state=original["state"],
        address_effective_at=address_effective_at,
        technical=technical,
    )

    event_id = make_id("anomaly", seed_ref, sim_date, seq)
    record_anomaly_event(
        conn,
        event_id=event_id,
        run_id=run_id,
        sim_date=sim_date,
        scenario_code=SCENARIO_DUPLICATE_IDENTITY,
        entity_type="customer",
        entity_id=duplicate_id,
        related_ids={"original_customer_id": original["customer_id"]},
        before_state={
            "customer_id": original["customer_id"],
            "email": original["email"],
        },
        after_state={
            "customer_id": duplicate_id,
            "email": original["email"],
            "original_customer_id": original["customer_id"],
        },
    )
    return event_id


def validate_duplicate_identity_effects(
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
            (run_id, sim_date, SCENARIO_DUPLICATE_IDENTITY),
        )
        events = cur.fetchall()

    for event in events:
        original_id = event["related_ids"]["original_customer_id"]
        duplicate_id = event["entity_id"]
        if duplicate_id == original_id:
            raise RuntimeError(
                f"duplicate identity postcondition failed: {event['event_id']} "
                "ids are not distinct"
            )
        original = _load_customer(conn, original_id)
        duplicate = _load_customer(conn, duplicate_id)
        if original["email"] != duplicate["email"] or not original["email"]:
            raise RuntimeError(
                f"duplicate identity postcondition failed: {event['event_id']} "
                "emails do not collide"
            )
        if duplicate["created_at"] != technical or duplicate["updated_at"] != technical:
            raise RuntimeError(
                f"duplicate identity postcondition failed: {event['event_id']} "
                "technical timestamps are not the processing day"
            )
        if _in_generated_customers(conn, duplicate_id):
            raise RuntimeError(
                f"duplicate identity postcondition failed: {event['event_id']} "
                "was written to generated_customers"
            )


def _load_original_candidates(
    conn: Connection,
    *,
    run_id: str | None,
) -> tuple[dict, ...]:
    sql = """
        SELECT customer_id, email, zip_code_prefix, city, state
        FROM ops_olist.customers
        WHERE is_deleted = false
          AND email IS NOT NULL
          AND btrim(email) <> ''
    """
    params: list = []
    if run_id is not None:
        sql += """
          AND customer_id NOT IN (
              SELECT entity_id
              FROM simulator_control.anomaly_events
              WHERE run_id = %s
                AND entity_type = 'customer'
              UNION
              SELECT related_ids->>'original_customer_id'
              FROM simulator_control.anomaly_events
              WHERE run_id = %s
                AND scenario_code = %s
          )
        """
        params.extend([run_id, run_id, SCENARIO_DUPLICATE_IDENTITY])
    sql += " ORDER BY customer_id"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return tuple(cur.fetchall())


def _customer_exists(conn: Connection, customer_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM ops_olist.customers WHERE customer_id = %s",
            (customer_id,),
        )
        return cur.fetchone() is not None


def _in_generated_customers(conn: Connection, customer_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1
            FROM simulator_control.generated_customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )
        return cur.fetchone() is not None


def _load_customer(conn: Connection, customer_id: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT customer_id, email, created_at, updated_at
            FROM ops_olist.customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError(f"customer {customer_id} not found")
    return row


def _insert_duplicate(
    conn: Connection,
    *,
    customer_id: str,
    email: str,
    zip_code_prefix: str,
    city: str,
    state: str,
    address_effective_at,
    technical,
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
                customer_id,
                email,
                zip_code_prefix,
                city,
                state,
                address_effective_at,
                technical,
                technical,
            ),
        )

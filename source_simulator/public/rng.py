"""Per-date RNG streams. Do not use process-wide random.random()."""

from __future__ import annotations

import hashlib
import random
from datetime import date

STREAM_ORDER_COUNT = "order_count"
STREAM_CUSTOMER_PICK = "customer_pick"
STREAM_NEW_CUSTOMER = "new_customer"
STREAM_BASKET = "basket"
STREAM_ADDRESS = "address"
STREAM_EMAIL = "email"
STREAM_DELETE = "delete"
STREAM_LIFECYCLE = "lifecycle"
STREAM_CLOCK = "clock"
STREAM_ANOMALY = "anomaly"
STREAM_BACKDATED = "backdated_address"
STREAM_BACKDATED_SCHEDULE = "backdated_address_schedule"
STREAM_BACKFILLED_SCHEDULE = "backfilled_order_schedule"
STREAM_DUPLICATE_SCHEDULE = "duplicate_identity_schedule"
STREAM_STALE_SCHEDULE = "stale_updated_at_schedule"
STREAM_SCHEMA_DRIFT_SCHEDULE = "schema_drift_schedule"
STREAM_ADDRESS_SEQUENCE = "address_sequence"
STREAM_PRODUCT_SEQUENCE = "product_sequence"


def stream_seed(master_seed: str, sim_date: date, stream: str) -> int:
    material = f"{master_seed}|{sim_date.isoformat()}|{stream}".encode()
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:16], "big")


def stream_rng(master_seed: str, sim_date: date, stream: str) -> random.Random:
    rng = random.Random()
    rng.seed(stream_seed(master_seed, sim_date, stream))
    return rng


def schedule_seed(master_seed: str, stream: str) -> int:
    material = f"{master_seed}|schedule|{stream}".encode()
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:16], "big")


def schedule_rng(master_seed: str, stream: str) -> random.Random:
    rng = random.Random()
    rng.seed(schedule_seed(master_seed, stream))
    return rng

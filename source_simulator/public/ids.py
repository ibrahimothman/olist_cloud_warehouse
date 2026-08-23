"""Deterministic opaque identifiers matching the Olist 32-character hex shape."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import date

IdExists = Callable[[str], bool]


def make_id(kind: str, master_seed: str, sim_date: date, seq: int) -> str:
    material = f"{kind}|{master_seed}|{sim_date.isoformat()}|{seq}".encode()
    return hashlib.md5(material).hexdigest()


def allocate_id(
    kind: str,
    master_seed: str,
    sim_date: date,
    exists: IdExists,
    *,
    start_seq: int = 0,
) -> tuple[str, int]:
    """Return (id, seq_used), bumping seq until exists(id) is false."""
    seq = start_seq
    while True:
        candidate = make_id(kind, master_seed, sim_date, seq)
        if not exists(candidate):
            return candidate, seq
        seq += 1


def customer_id(master_seed: str, sim_date: date, seq: int) -> str:
    return make_id("customer", master_seed, sim_date, seq)


def order_id(master_seed: str, sim_date: date, seq: int) -> str:
    return make_id("order", master_seed, sim_date, seq)


def synthetic_email(customer_id_value: str) -> str:
    return f"customer_{customer_id_value}@olist.example"


def corrected_email(customer_id_value: str, sim_date: date) -> str:
    return f"customer_{customer_id_value}_{sim_date.strftime('%Y%m%d')}@olist.example"

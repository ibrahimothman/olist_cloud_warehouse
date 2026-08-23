"""Prove determinism on two clean runs, then leave the database at Day 0."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from source_simulator.private.answer_key import export_answer_key
from source_simulator.public.clock import (
    DURATION_DAYS,
    END_DATE,
    GENERATOR_VERSION,
    START_DATE,
)
from source_simulator.public.db import connect_db
from source_simulator.public.day import simulate_until_done
from source_simulator.public.runs import ensure_run, get_run

FREEZE_RECORD = PROJECT_ROOT / "docs" / "freeze-record.md"


def reset_day0() -> None:
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "load_ops_olist.py")],
        cwd=PROJECT_ROOT,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("Day 0 reset failed")


def source_fingerprint(conn) -> str:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT json_build_object(
                'customers', (SELECT count(*) FROM ops_olist.customers),
                'orders', (SELECT count(*) FROM ops_olist.orders),
                'order_items', (SELECT count(*) FROM ops_olist.order_items),
                'products', (SELECT count(*) FROM ops_olist.products),
                'sellers', (SELECT count(*) FROM ops_olist.sellers),
                'generated_orders',
                    (SELECT count(*) FROM simulator_control.generated_orders),
                'generated_customers',
                    (SELECT count(*) FROM simulator_control.generated_customers)
            )::text
            """
        )
        payload = cur.fetchone()[0]
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run_until_done(seed_ref: str) -> tuple[str, str]:
    with connect_db() as conn:
        conn.autocommit = True
        run = ensure_run(conn, seed_ref)
        if run["status"] == "completed":
            raise RuntimeError(
                f"run {run['run_id']} is already completed; reset Day 0 first"
            )
        if run["generator_version"] != GENERATOR_VERSION:
            raise RuntimeError(
                f"run version {run['generator_version']} does not match "
                f"{GENERATOR_VERSION}"
            )
        days = simulate_until_done(conn, run["run_id"])
        finished = get_run(conn, run["run_id"])
        if finished is None or finished["status"] != "completed":
            raise RuntimeError("freeze run did not complete the calendar")
        if days != DURATION_DAYS:
            raise RuntimeError(
                f"freeze run committed {days} days, expected {DURATION_DAYS}"
            )
        _, digest = export_answer_key(conn, run["run_id"])
        fingerprint = source_fingerprint(conn)
    return digest, fingerprint


def write_freeze_record(*, seed_ref: str, digest: str, fingerprint: str) -> None:
    FREEZE_RECORD.write_text(
        "\n".join(
            [
                "# Frozen Source Simulator",
                "",
                "Status: Frozen  ",
                "Frozen: 2026-08-23",
                "",
                "This record is reveal-free. It does not contain anomaly dates,",
                "identifiers, or answer-key contents.",
                "",
                "| Field | Value |",
                "| --- | --- |",
                f"| `generator_version` | `{GENERATOR_VERSION}` |",
                f"| calendar | `{START_DATE}` to `{END_DATE}` ({DURATION_DAYS} days) |",
                f"| `seed_ref` | `{seed_ref}` |",
                f"| `answer_key_sha256` | `{digest}` |",
                f"| `source_fingerprint` | `{fingerprint}` |",
                "| database state | Day 0 baseline |",
                "",
                "Two clean `--until-done` runs from the same baseline matched.",
                "The database was then reset to Day 0. Warehouse work starts",
                "there and advances one day at a time. See `docs/replay-runbook.md`.",
                "",
                "Do not open `validation/answer_key/` until evaluation.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Freeze the simulator: two matching full runs, then Day 0."
    )
    parser.add_argument("--seed-ref", default="public-dev")
    args = parser.parse_args()

    def log(message: str) -> None:
        print(message, flush=True)

    log(f"freeze generator_version={GENERATOR_VERSION} seed_ref={args.seed_ref}")
    log("reset 1: Day 0")
    reset_day0()
    log("run 1: until-done")
    digest_1, fingerprint_1 = run_until_done(args.seed_ref)
    log(f"run 1 answer_key_sha256={digest_1}")
    log("reset 2: Day 0")
    reset_day0()
    log("run 2: until-done")
    digest_2, fingerprint_2 = run_until_done(args.seed_ref)
    log(f"run 2 answer_key_sha256={digest_2}")
    if digest_1 != digest_2 or fingerprint_1 != fingerprint_2:
        raise RuntimeError(
            "freeze failed: the two clean runs did not match"
        )
    log("runs matched")
    log("reset 3: Day 0 for warehouse replay")
    reset_day0()
    write_freeze_record(
        seed_ref=args.seed_ref,
        digest=digest_1,
        fingerprint=fingerprint_1,
    )
    log(f"wrote {FREEZE_RECORD.relative_to(PROJECT_ROOT)}")
    log(f"answer_key_sha256={digest_1}")
    log("database is at Day 0")


if __name__ == "__main__":
    main()

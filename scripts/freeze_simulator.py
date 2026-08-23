"""Prove determinism, then leave the database at Day 0.

Two `--until-done` runs must match. Ninety separate `--days 1` processes
must match the same fingerprints. Warehouse work uses the second path.
"""

from __future__ import annotations

import argparse
import hashlib
import re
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
from source_simulator.public.runs import ensure_run, get_run, run_id_for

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


def parse_freeze_record(text: str | None = None) -> dict[str, str]:
    payload = FREEZE_RECORD.read_text(encoding="utf-8") if text is None else text
    fields: dict[str, str] = {}
    for key in (
        "generator_version",
        "seed_ref",
        "answer_key_sha256",
        "source_fingerprint",
    ):
        match = re.search(rf"\| `{re.escape(key)}` \| `([^`]+)` \|", payload)
        if match is None:
            raise RuntimeError(f"freeze record missing {key}")
        fields[key] = match.group(1)
    return fields


def run_one_replay_day(seed_ref: str) -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "run_simulator.py"),
            "--seed-ref",
            seed_ref,
            "--days",
            "1",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "replay --days 1 failed:\n"
            f"{result.stdout}\n{result.stderr}"
        )


def run_replay_loop(seed_ref: str, log) -> tuple[str, str]:
    for index in range(DURATION_DAYS):
        run_one_replay_day(seed_ref)
        log(f"replay process {index + 1}/{DURATION_DAYS}")
    with connect_db() as conn:
        conn.autocommit = True
        finished = get_run(conn, run_id_for(seed_ref))
        if finished is None or finished["status"] != "completed":
            raise RuntimeError("replay loop did not complete the calendar")
        _, digest = export_answer_key(conn, finished["run_id"])
        fingerprint = source_fingerprint(conn)
    return digest, fingerprint


def assert_matches_freeze(
    *,
    digest: str,
    fingerprint: str,
    expected: dict[str, str],
) -> None:
    if (
        digest != expected["answer_key_sha256"]
        or fingerprint != expected["source_fingerprint"]
    ):
        raise RuntimeError(
            "replay loop diverged from freeze record\n"
            f"  answer_key expected {expected['answer_key_sha256']} got {digest}\n"
            f"  fingerprint expected {expected['source_fingerprint']} got {fingerprint}"
        )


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
                "Ninety separate `--days 1` processes then matched the same",
                "`answer_key_sha256` and `source_fingerprint`. The database was",
                "reset to Day 0. Warehouse work starts there and advances one",
                "day at a time. See `docs/replay-runbook.md`.",
                "",
                "Do not open `validation/answer_key/` until evaluation.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def verify_replay(seed_ref: str, log) -> tuple[str, str]:
    expected = parse_freeze_record()
    if expected["generator_version"] != GENERATOR_VERSION:
        raise RuntimeError(
            f"freeze record version {expected['generator_version']} does not "
            f"match {GENERATOR_VERSION}"
        )
    if expected["seed_ref"] != seed_ref:
        raise RuntimeError(
            f"freeze record seed_ref {expected['seed_ref']} does not match "
            f"{seed_ref}"
        )
    log("reset: Day 0")
    reset_day0()
    log(f"run: {DURATION_DAYS} separate --days 1 processes")
    digest, fingerprint = run_replay_loop(seed_ref, log)
    log(f"replay answer_key_sha256={digest}")
    log(f"replay source_fingerprint={fingerprint}")
    assert_matches_freeze(
        digest=digest,
        fingerprint=fingerprint,
        expected=expected,
    )
    log("replay loop matched freeze record")
    log("reset: Day 0 for warehouse replay")
    reset_day0()
    return digest, fingerprint


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Freeze the simulator: two matching until-done runs, one matching "
            "replay loop, then Day 0."
        )
    )
    parser.add_argument("--seed-ref", default="public-dev")
    parser.add_argument(
        "--verify-replay",
        action="store_true",
        help=(
            "From Day 0, run --days 1 ninety times and compare against "
            "docs/freeze-record.md. Do not rewrite the freeze record."
        ),
    )
    args = parser.parse_args()

    def log(message: str) -> None:
        print(message, flush=True)

    if args.verify_replay:
        log(
            f"verify-replay generator_version={GENERATOR_VERSION} "
            f"seed_ref={args.seed_ref}"
        )
        verify_replay(args.seed_ref, log)
        log("database is at Day 0")
        return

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
    log("reset 3: Day 0")
    reset_day0()
    log(f"run 3: {DURATION_DAYS} separate --days 1 processes")
    digest_3, fingerprint_3 = run_replay_loop(args.seed_ref, log)
    log(f"run 3 answer_key_sha256={digest_3}")
    assert_matches_freeze(
        digest=digest_3,
        fingerprint=fingerprint_3,
        expected={
            "answer_key_sha256": digest_1,
            "source_fingerprint": fingerprint_1,
        },
    )
    log("replay loop matched until-done")
    write_freeze_record(
        seed_ref=args.seed_ref,
        digest=digest_1,
        fingerprint=fingerprint_1,
    )
    log(f"wrote {FREEZE_RECORD.relative_to(PROJECT_ROOT)}")
    log("reset 4: Day 0 for warehouse replay")
    reset_day0()
    log(f"answer_key_sha256={digest_1}")
    log("database is at Day 0")


if __name__ == "__main__":
    main()

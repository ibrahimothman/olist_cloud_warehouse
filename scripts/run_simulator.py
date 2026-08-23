from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from source_simulator.private.answer_key import export_answer_key
from source_simulator.public.clock import (
    DURATION_DAYS,
    END_DATE,
    START_DATE,
    extract_cutoff,
    next_sim_date,
)
from source_simulator.public.db import connect_db
from source_simulator.public.day import simulate_until_done
from source_simulator.public.replay import resolve_max_days
from source_simulator.public.runs import ensure_run, get_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Advance the ops_olist simulator. Default is one committed day "
            "so the warehouse can extract that cutoff before the source moves again."
        )
    )
    parser.add_argument(
        "--seed-ref",
        default="public-dev",
        help="Private seed reference stored on simulator_control.runs",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        metavar="N",
        help="Commit at most N more simulated days this process. Default: 1.",
    )
    parser.add_argument(
        "--until-done",
        action="store_true",
        help="Advance through the remaining calendar. Use for freeze generation.",
    )
    return parser


def _print_cutoff(last_completed) -> None:
    cutoff = extract_cutoff(last_completed)
    nxt = next_sim_date(last_completed)
    print(f"committed_date={last_completed.isoformat() if last_completed else 'day-0'}")
    print(f"extract_cutoff={cutoff.isoformat()}")
    print(f"next_date={nxt.isoformat() if nxt else 'none'}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        max_days = resolve_max_days(days=args.days, until_done=args.until_done)
    except ValueError as exc:
        parser.error(str(exc))

    with connect_db() as conn:
        conn.autocommit = True
        run = ensure_run(conn, args.seed_ref)
        run_id = run["run_id"]
        print(
            f"run_id={run_id} seed_ref={args.seed_ref} "
            f"status={run['status']} last_completed={run['last_completed_date']}"
        )
        print(f"calendar {START_DATE} -> {END_DATE} ({DURATION_DAYS} days)")
        if max_days is None:
            print("mode=until-done")
        else:
            print(f"mode=replay days={max_days}")
        print("extract before this process:")
        _print_cutoff(run["last_completed_date"])

        days = simulate_until_done(conn, run_id, max_days=max_days)
        finished = get_run(conn, run_id)
        print(f"days committed this process: {days}")
        if finished is not None:
            print(
                f"status={finished['status']} "
                f"last_completed={finished['last_completed_date']}"
            )
            print("extract after this process:")
            _print_cutoff(finished["last_completed_date"])
            if finished["status"] == "completed":
                _, digest = export_answer_key(conn, run_id)
                print(f"answer_key_sha256={digest}")


if __name__ == "__main__":
    main()

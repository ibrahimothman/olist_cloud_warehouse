from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from source_simulator.private.answer_key import export_answer_key
from source_simulator.public.db import connect_db
from source_simulator.public.runs import run_id_for


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export the sealed answer key for a completed simulator run."
    )
    parser.add_argument("--seed-ref", default="public-dev")
    args = parser.parse_args()

    run_id = run_id_for(args.seed_ref)
    with connect_db() as conn:
        conn.autocommit = True
        _, digest = export_answer_key(conn, run_id)
    print(f"answer_key_sha256={digest}")


if __name__ == "__main__":
    main()

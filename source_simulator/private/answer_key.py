"""Export sealed answer-key JSONL and checksum after a completed run."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from psycopg import Connection
from psycopg.rows import dict_row

from source_simulator.private.schedule import (
    SCENARIO_BACKDATED_ADDRESS,
    SCENARIO_BACKFILLED_ORDER,
    SCENARIO_DUPLICATE_IDENTITY,
    SCENARIO_SCHEMA_DRIFT,
    SCENARIO_STALE_UPDATED_AT,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ANSWER_KEY_DIR = PROJECT_ROOT / "validation" / "answer_key"
ANSWER_KEY_NAME = "answer_key.jsonl"
CHECKSUM_NAME = "answer_key.sha256"

CAPABILITY_BY_SCENARIO = {
    SCENARIO_BACKDATED_ADDRESS: "Backdated changes",
    SCENARIO_BACKFILLED_ORDER: "Backfilled historical fact",
    SCENARIO_DUPLICATE_IDENTITY: "Duplicate customer identity",
    SCENARIO_STALE_UPDATED_AT: "Incremental watermark completeness",
    SCENARIO_SCHEMA_DRIFT: "Additive schema change",
}


def answer_key_record(row: dict[str, Any]) -> dict[str, Any]:
    scenario = row["scenario_code"]
    return {
        "after_state": row["after_state"],
        "before_state": row["before_state"],
        "capability": CAPABILITY_BY_SCENARIO[scenario],
        "entity_id": row["entity_id"],
        "entity_type": row["entity_type"],
        "event_id": row["event_id"],
        "generator_version": row["generator_version"],
        "related_ids": row["related_ids"],
        "run_id": row["run_id"],
        "scenario_code": scenario,
        "sim_date": _json_value(row["sim_date"]),
    }


def render_answer_key_jsonl(rows: list[dict[str, Any]]) -> str:
    lines = [
        json.dumps(answer_key_record(row), sort_keys=True, separators=(",", ":"))
        for row in rows
    ]
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_answer_key_files(payload: str, directory: Path) -> tuple[Path, str]:
    """Write JSONL and checksum using the same LF bytes that were hashed."""
    digest = sha256_text(payload)
    directory.mkdir(parents=True, exist_ok=True)
    jsonl_path = directory / ANSWER_KEY_NAME
    checksum_path = directory / CHECKSUM_NAME
    # write_bytes keeps LF on Windows; write_text would translate to CRLF.
    jsonl_path.write_bytes(payload.encode("utf-8"))
    checksum_path.write_bytes(f"{digest}  {ANSWER_KEY_NAME}\n".encode("utf-8"))
    return jsonl_path, digest


def export_answer_key(conn: Connection, run_id: str) -> tuple[Path, str]:
    rows = _load_events(conn, run_id)
    payload = render_answer_key_jsonl(rows)
    return write_answer_key_files(payload, ANSWER_KEY_DIR)


def _load_events(conn: Connection, run_id: str) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT
                event_id,
                run_id,
                sim_date,
                scenario_code,
                entity_type,
                entity_id,
                related_ids,
                before_state,
                after_state,
                generator_version
            FROM simulator_control.anomaly_events
            WHERE run_id = %s
            ORDER BY sim_date, event_id
            """,
            (run_id,),
        )
        return list(cur.fetchall())


def _json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value

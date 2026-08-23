from __future__ import annotations

import hashlib
import tempfile
import unittest
from datetime import date
from pathlib import Path

from source_simulator.private.answer_key import (
    ANSWER_KEY_NAME,
    CHECKSUM_NAME,
    render_answer_key_jsonl,
    sha256_text,
    write_answer_key_files,
)
from source_simulator.private.schedule import SCENARIO_BACKDATED_ADDRESS


class AnswerKeyTests(unittest.TestCase):
    def test_jsonl_is_stable_and_ordered(self) -> None:
        rows = [
            {
                "event_id": "b",
                "run_id": "run",
                "sim_date": date(2018, 11, 5),
                "scenario_code": SCENARIO_BACKDATED_ADDRESS,
                "entity_type": "customer",
                "entity_id": "c2",
                "related_ids": {},
                "before_state": {"email": "old"},
                "after_state": {"email": "new"},
                "generator_version": "0.1.0",
            },
            {
                "event_id": "a",
                "run_id": "run",
                "sim_date": date(2018, 11, 5),
                "scenario_code": SCENARIO_BACKDATED_ADDRESS,
                "entity_type": "customer",
                "entity_id": "c1",
                "related_ids": {},
                "before_state": {"email": "old"},
                "after_state": {"email": "new"},
                "generator_version": "0.1.0",
            },
        ]
        first = render_answer_key_jsonl(rows)
        second = render_answer_key_jsonl(rows)
        self.assertEqual(first, second)
        self.assertTrue(first.endswith("\n"))
        self.assertEqual(len(first.splitlines()), 2)
        self.assertIn("Backdated changes", first)
        self.assertEqual(sha256_text(first), sha256_text(second))

    def test_empty_key_has_stable_checksum(self) -> None:
        self.assertEqual(render_answer_key_jsonl([]), "")
        self.assertEqual(
            sha256_text(""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        )

    def test_exported_checksum_matches_file_bytes(self) -> None:
        payload = '{"a":1}\n{"b":2}\n'
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            jsonl_path, digest = write_answer_key_files(payload, directory)
            file_bytes = jsonl_path.read_bytes()
            self.assertEqual(file_bytes, payload.encode("utf-8"))
            self.assertNotIn(b"\r\n", file_bytes)
            self.assertEqual(hashlib.sha256(file_bytes).hexdigest(), digest)
            checksum_bytes = (directory / CHECKSUM_NAME).read_bytes()
            self.assertEqual(
                checksum_bytes,
                f"{digest}  {ANSWER_KEY_NAME}\n".encode("utf-8"),
            )


if __name__ == "__main__":
    unittest.main()

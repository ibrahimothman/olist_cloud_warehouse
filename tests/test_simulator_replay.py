from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from source_simulator.public.replay import resolve_max_days

_FREEZE_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "freeze_simulator.py"


def _parse_freeze_record(text: str) -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("freeze_simulator", _FREEZE_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load freeze_simulator.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.parse_freeze_record(text)


class ReplayCliTests(unittest.TestCase):
    def test_default_is_one_day(self) -> None:
        self.assertEqual(resolve_max_days(days=None, until_done=False), 1)

    def test_until_done_has_no_day_cap(self) -> None:
        self.assertIsNone(resolve_max_days(days=None, until_done=True))

    def test_explicit_days_are_kept(self) -> None:
        self.assertEqual(resolve_max_days(days=3, until_done=False), 3)

    def test_modes_are_mutually_exclusive(self) -> None:
        with self.assertRaises(ValueError):
            resolve_max_days(days=1, until_done=True)

    def test_days_must_be_positive(self) -> None:
        with self.assertRaises(ValueError):
            resolve_max_days(days=0, until_done=False)

    def test_parse_freeze_record_reads_checksums(self) -> None:
        fields = _parse_freeze_record(
            "\n".join(
                [
                    "| `generator_version` | `1.0.0` |",
                    "| `seed_ref` | `public-dev` |",
                    "| `answer_key_sha256` | `abc` |",
                    "| `source_fingerprint` | `def` |",
                ]
            )
        )
        self.assertEqual(fields["answer_key_sha256"], "abc")
        self.assertEqual(fields["source_fingerprint"], "def")

from __future__ import annotations

import unittest

from source_simulator.public.replay import resolve_max_days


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

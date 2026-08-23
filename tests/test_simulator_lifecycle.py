from __future__ import annotations

import unittest
from random import Random

from source_simulator.public.clock import START_DATE
from source_simulator.public.lifecycle import (
    CANCEL_FROM_CREATED,
    HAPPY_PATH,
    TERMINAL_STATUSES,
    UNAVAILABLE_FROM_APPROVED,
    is_terminal,
    next_status,
)
from source_simulator.public.rng import STREAM_LIFECYCLE, stream_rng


class _FixedRandom:
    def __init__(self, value: float) -> None:
        self.value = value

    def random(self) -> float:
        return self.value


class LifecycleTests(unittest.TestCase):
    def test_happy_path_is_forward_only(self) -> None:
        self.assertEqual(
            list(HAPPY_PATH),
            ["created", "approved", "invoiced", "processing", "shipped"],
        )
        self.assertEqual(HAPPY_PATH["shipped"], "delivered")
        self.assertTrue(TERMINAL_STATUSES.isdisjoint(HAPPY_PATH))

    def test_next_status_follows_happy_path(self) -> None:
        rng = _FixedRandom(0.999)
        self.assertEqual(next_status("created", rng), "approved")
        self.assertEqual(next_status("approved", rng), "invoiced")
        self.assertEqual(next_status("invoiced", rng), "processing")
        self.assertEqual(next_status("processing", rng), "shipped")
        self.assertEqual(next_status("shipped", rng), "delivered")

    def test_created_can_cancel(self) -> None:
        self.assertEqual(next_status("created", _FixedRandom(0.0)), "canceled")
        self.assertEqual(
            next_status("created", _FixedRandom(CANCEL_FROM_CREATED)),
            "approved",
        )

    def test_approved_can_become_unavailable(self) -> None:
        self.assertEqual(next_status("approved", _FixedRandom(0.0)), "unavailable")
        self.assertEqual(
            next_status("approved", _FixedRandom(UNAVAILABLE_FROM_APPROVED)),
            "invoiced",
        )

    def test_terminal_statuses_do_not_advance(self) -> None:
        for status in TERMINAL_STATUSES:
            self.assertTrue(is_terminal(status))
            with self.assertRaises(ValueError):
                next_status(status, _FixedRandom(0.5))

    def test_next_status_is_stable_for_a_stream(self) -> None:
        rng = stream_rng("public-dev", START_DATE, STREAM_LIFECYCLE)
        first = [next_status("created", rng) for _ in range(50)]
        rng = stream_rng("public-dev", START_DATE, STREAM_LIFECYCLE)
        second = [next_status("created", rng) for _ in range(50)]
        self.assertEqual(first, second)

    def test_early_exit_rates_are_near_configured(self) -> None:
        canceled = sum(
            next_status("created", Random(seed)) == "canceled"
            for seed in range(10_000)
        )
        unavailable = sum(
            next_status("approved", Random(seed)) == "unavailable"
            for seed in range(10_000)
        )
        self.assertGreater(canceled, 40)
        self.assertLess(canceled, 80)
        self.assertGreater(unavailable, 40)
        self.assertLess(unavailable, 80)


if __name__ == "__main__":
    unittest.main()

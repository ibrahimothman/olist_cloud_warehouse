from __future__ import annotations

import unittest
from datetime import date
from random import Random

from source_simulator.public.address_sequences import ADDRESS_SEQUENCE_COUNT
from source_simulator.public.planning import after_fact_date, plan_sequence_dates
from source_simulator.public.clock import simulated_dates


class AddressSequencePlanTests(unittest.TestCase):
    def test_pairs_are_unique_and_ordered(self) -> None:
        calendar = simulated_dates()
        pairs = plan_sequence_dates(Random(0), calendar, ADDRESS_SEQUENCE_COUNT)
        self.assertEqual(len(pairs), ADDRESS_SEQUENCE_COUNT)
        befores = [before for before, _ in pairs]
        changes = [change for _, change in pairs]
        self.assertEqual(len(set(befores)), ADDRESS_SEQUENCE_COUNT)
        self.assertEqual(len(set(changes)), ADDRESS_SEQUENCE_COUNT)
        self.assertFalse(set(befores) & set(changes))
        for before, change in pairs:
            self.assertLess(before, change)
            self.assertIn(before, calendar)
            self.assertIn(change, calendar)
            self.assertNotEqual(change, calendar[-1])
            self.assertEqual(after_fact_date(change), calendar[calendar.index(change) + 1])

    def test_plan_is_deterministic(self) -> None:
        calendar = simulated_dates()
        self.assertEqual(
            plan_sequence_dates(Random(7), calendar, ADDRESS_SEQUENCE_COUNT),
            plan_sequence_dates(Random(7), calendar, ADDRESS_SEQUENCE_COUNT),
        )
        self.assertNotEqual(
            plan_sequence_dates(Random(7), calendar, ADDRESS_SEQUENCE_COUNT),
            plan_sequence_dates(Random(8), calendar, ADDRESS_SEQUENCE_COUNT),
        )

    def test_after_fact_is_the_next_day(self) -> None:
        calendar = simulated_dates()
        self.assertEqual(after_fact_date(calendar[0]), calendar[1])
        with self.assertRaises(RuntimeError):
            after_fact_date(calendar[-1])

    def test_short_calendar_is_rejected(self) -> None:
        with self.assertRaises(RuntimeError):
            plan_sequence_dates(
                Random(0),
                (date(2018, 10, 18), date(2018, 10, 19)),
                count=3,
            )

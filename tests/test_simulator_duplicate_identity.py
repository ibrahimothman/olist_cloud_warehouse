from __future__ import annotations

import unittest

from source_simulator.private.schedule import (
    ANOMALY_EVENT_COUNT,
    SCENARIO_DUPLICATE_IDENTITY,
    duplicate_identity_dates,
    scheduled_scenarios,
)
from source_simulator.private.validate import scheduled_anomaly_count
from source_simulator.public.clock import START_DATE


class DuplicateIdentityTests(unittest.TestCase):
    def test_start_date_is_not_scheduled(self) -> None:
        self.assertNotIn(
            SCENARIO_DUPLICATE_IDENTITY,
            scheduled_scenarios(START_DATE),
        )
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_schedule_is_seed_derived_and_disjoint(self) -> None:
        first = duplicate_identity_dates("public-dev")
        second = duplicate_identity_dates("public-dev")
        other = duplicate_identity_dates("other-seed")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), ANOMALY_EVENT_COUNT)
        for sim_date in first:
            self.assertNotEqual(sim_date, START_DATE)
            self.assertEqual(
                scheduled_scenarios(sim_date, "public-dev"),
                (SCENARIO_DUPLICATE_IDENTITY,),
            )


if __name__ == "__main__":
    unittest.main()

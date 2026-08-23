from __future__ import annotations

import unittest

from source_simulator.private.schedule import (
    ANOMALY_EVENT_COUNT,
    SCENARIO_STALE_UPDATED_AT,
    scheduled_scenarios,
    stale_updated_at_dates,
)
from source_simulator.private.validate import scheduled_anomaly_count
from source_simulator.public.clock import START_DATE
from source_simulator.public.ids import corrected_email, synthetic_email


class StaleUpdatedAtTests(unittest.TestCase):
    def test_start_date_is_not_scheduled(self) -> None:
        self.assertNotIn(SCENARIO_STALE_UPDATED_AT, scheduled_scenarios(START_DATE))
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_schedule_is_seed_derived_and_disjoint(self) -> None:
        first = stale_updated_at_dates("public-dev")
        second = stale_updated_at_dates("public-dev")
        other = stale_updated_at_dates("other-seed")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), ANOMALY_EVENT_COUNT)
        for sim_date in first:
            self.assertNotEqual(sim_date, START_DATE)
            self.assertEqual(
                scheduled_scenarios(sim_date, "public-dev"),
                (SCENARIO_STALE_UPDATED_AT,),
            )

    def test_correction_email_differs_from_original(self) -> None:
        customer_id = "0178b244a5c281fb2ade54038dd4b161"
        self.assertNotEqual(
            synthetic_email(customer_id),
            corrected_email(customer_id, START_DATE),
        )


if __name__ == "__main__":
    unittest.main()

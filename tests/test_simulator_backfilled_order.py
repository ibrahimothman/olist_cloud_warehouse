from __future__ import annotations

import unittest
from random import Random

from source_simulator.private.backfilled_order import earlier_purchase_time
from source_simulator.private.schedule import (
    ANOMALY_EVENT_COUNT,
    SCENARIO_BACKFILLED_ORDER,
    backfilled_order_dates,
    scheduled_scenarios,
)
from source_simulator.private.validate import scheduled_anomaly_count
from source_simulator.public.clock import START_DATE


class BackfilledOrderTests(unittest.TestCase):
    def test_start_date_is_not_scheduled(self) -> None:
        self.assertNotIn(SCENARIO_BACKFILLED_ORDER, scheduled_scenarios(START_DATE))
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_schedule_is_seed_derived_and_disjoint(self) -> None:
        first = backfilled_order_dates("public-dev")
        second = backfilled_order_dates("public-dev")
        other = backfilled_order_dates("other-seed")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), ANOMALY_EVENT_COUNT)
        for sim_date in first:
            self.assertNotEqual(sim_date, START_DATE)
            self.assertEqual(
                scheduled_scenarios(sim_date, "public-dev"),
                (SCENARIO_BACKFILLED_ORDER,),
            )

    def test_purchase_is_before_simulation_start(self) -> None:
        for seed in range(50):
            purchase = earlier_purchase_time(Random(seed))
            self.assertLess(purchase.date(), START_DATE)


if __name__ == "__main__":
    unittest.main()

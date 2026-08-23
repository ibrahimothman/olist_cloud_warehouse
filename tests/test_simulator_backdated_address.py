from __future__ import annotations

import unittest
from datetime import datetime
from random import Random

from source_simulator.private.backdated_address import (
    choose_effective_at,
    purchases_matching_profile,
    _split_orders,
)
from source_simulator.private.schedule import (
    BACKDATED_EVENT_COUNT,
    BACKDATED_TAIL_DAYS,
    SCENARIO_BACKDATED_ADDRESS,
    backdated_address_dates,
    scheduled_scenarios,
)
from source_simulator.private.validate import scheduled_anomaly_count
from source_simulator.public.clock import END_DATE, START_DATE, next_sim_date, simulated_dates


class BackdatedAddressTests(unittest.TestCase):
    def test_start_date_is_not_scheduled(self) -> None:
        self.assertEqual(scheduled_scenarios(START_DATE), ())
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_schedule_is_sparse(self) -> None:
        scheduled_days = sum(
            1 for sim_date in simulated_dates() if scheduled_scenarios(sim_date)
        )
        self.assertGreater(scheduled_days, 0)
        self.assertLess(scheduled_days, 20)

    def test_backdated_dates_are_seed_derived_and_off_the_tail(self) -> None:
        first = backdated_address_dates("public-dev")
        second = backdated_address_dates("public-dev")
        other = backdated_address_dates("other-seed")
        tail = set(simulated_dates()[-BACKDATED_TAIL_DAYS:])
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), BACKDATED_EVENT_COUNT)
        for sim_date in first:
            self.assertNotEqual(sim_date, START_DATE)
            self.assertNotIn(sim_date, tail)
            self.assertIsNotNone(next_sim_date(sim_date))
            self.assertLess(sim_date, END_DATE)
            self.assertEqual(
                scheduled_scenarios(sim_date, "public-dev"),
                (SCENARIO_BACKDATED_ADDRESS,),
            )

    def test_choose_effective_at_stays_between_purchases(self) -> None:
        purchases = (
            datetime(2017, 5, 10, 10, 0, 0),
            datetime(2018, 7, 28, 15, 30, 0),
            datetime(2018, 9, 2, 8, 0, 0),
        )
        for seed in range(50):
            effective = choose_effective_at(purchases, Random(seed))
            before = [value for value in purchases if value < effective]
            after = [value for value in purchases if value >= effective]
            self.assertTrue(before)
            self.assertTrue(after)
            self.assertGreater(effective, purchases[0])
            self.assertLess(effective, purchases[-1])

    def test_profile_matching_purchases_drop_other_cities(self) -> None:
        purchases = (
            ("early-other", datetime(2017, 5, 10, 10, 0, 0), "13000", "campinas", "SP"),
            ("before", datetime(2018, 3, 1, 9, 0, 0), "01000", "sao paulo", "SP"),
            ("contested", datetime(2018, 7, 28, 15, 30, 0), "01000", "sao paulo", "SP"),
        )
        matched = purchases_matching_profile(
            purchases,
            "01000",
            "sao paulo",
            "SP",
        )
        self.assertEqual(
            [row[0] for row in matched],
            ["before", "contested"],
        )

    def test_split_orders_uses_purchase_time(self) -> None:
        purchases = (
            ("before", datetime(2018, 3, 1, 9, 0, 0), "01000", "sao paulo", "SP"),
            ("contested", datetime(2018, 7, 28, 15, 30, 0), "01000", "sao paulo", "SP"),
        )
        before_ids, contested_ids = _split_orders(
            purchases,
            datetime(2018, 5, 1, 12, 0, 0),
        )
        self.assertEqual(before_ids, ["before"])
        self.assertEqual(contested_ids, ["contested"])

    def test_choose_effective_at_requires_a_gap(self) -> None:
        instant = datetime(2018, 1, 1, 12, 0, 0)
        with self.assertRaises(RuntimeError):
            choose_effective_at((instant, instant), Random(0))

from __future__ import annotations

import unittest

from source_simulator.private.schedule import (
    ANOMALY_EVENT_COUNT,
    BACKDATED_TAIL_DAYS,
    SCENARIO_BACKDATED_ADDRESS,
    SCENARIO_BACKFILLED_ORDER,
    SCENARIO_DUPLICATE_IDENTITY,
    SCENARIO_SCHEMA_DRIFT,
    SCENARIO_STALE_UPDATED_AT,
    SCHEMA_DRIFT_EVENT_COUNT,
    SCHEMA_DRIFT_HEAD_DAYS,
    SCHEMA_DRIFT_TAIL_DAYS,
    scheduled_scenarios,
    scenario_dates,
)
from source_simulator.public.clock import START_DATE, simulated_dates

_COUNTED = {
    SCENARIO_BACKDATED_ADDRESS: ANOMALY_EVENT_COUNT,
    SCENARIO_BACKFILLED_ORDER: ANOMALY_EVENT_COUNT,
    SCENARIO_DUPLICATE_IDENTITY: ANOMALY_EVENT_COUNT,
    SCENARIO_STALE_UPDATED_AT: ANOMALY_EVENT_COUNT,
    SCENARIO_SCHEMA_DRIFT: SCHEMA_DRIFT_EVENT_COUNT,
}


class AnomalyScheduleTests(unittest.TestCase):
    def test_classes_are_disjoint_and_sparse(self) -> None:
        dates_by_class = {
            code: scenario_dates(code, "public-dev")
            for code in _COUNTED
        }
        combined: set = set()
        for code, dates in dates_by_class.items():
            self.assertEqual(len(dates), _COUNTED[code])
            self.assertTrue(dates.isdisjoint(combined))
            combined.update(dates)
            for sim_date in dates:
                self.assertEqual(
                    scheduled_scenarios(sim_date, "public-dev"),
                    (code,),
                )
        self.assertEqual(len(combined), sum(_COUNTED.values()))
        self.assertNotIn(START_DATE, combined)

    def test_later_fact_classes_exclude_their_tails(self) -> None:
        calendar = simulated_dates()
        tail = set(calendar[-BACKDATED_TAIL_DAYS:])
        self.assertTrue(
            scenario_dates(SCENARIO_BACKDATED_ADDRESS, "public-dev").isdisjoint(tail)
        )
        drift = scenario_dates(SCENARIO_SCHEMA_DRIFT, "public-dev")
        self.assertTrue(drift.isdisjoint(set(calendar[:SCHEMA_DRIFT_HEAD_DAYS])))
        self.assertTrue(drift.isdisjoint(set(calendar[-SCHEMA_DRIFT_TAIL_DAYS:])))
        others = (
            scenario_dates(SCENARIO_BACKFILLED_ORDER, "public-dev")
            | scenario_dates(SCENARIO_DUPLICATE_IDENTITY, "public-dev")
            | scenario_dates(SCENARIO_STALE_UPDATED_AT, "public-dev")
        )
        self.assertTrue(others <= set(calendar[1:]))

    def test_seed_changes_the_calendar(self) -> None:
        first = {code: scenario_dates(code, "public-dev") for code in _COUNTED}
        second = {code: scenario_dates(code, "other-seed") for code in _COUNTED}
        self.assertNotEqual(first, second)

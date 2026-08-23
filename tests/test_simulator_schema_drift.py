from __future__ import annotations

import unittest

from source_simulator.private.schedule import (
    SCHEMA_DRIFT_EVENT_COUNT,
    SCENARIO_SCHEMA_DRIFT,
    schema_drift_dates,
    scheduled_scenarios,
)
from source_simulator.private.schema_drift import drifted_value
from source_simulator.private.validate import scheduled_anomaly_count
from source_simulator.public.clock import START_DATE


class SchemaDriftTests(unittest.TestCase):
    def test_start_date_is_not_scheduled(self) -> None:
        self.assertNotIn(SCENARIO_SCHEMA_DRIFT, scheduled_scenarios(START_DATE))
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_schedule_is_seed_derived_and_once(self) -> None:
        first = schema_drift_dates("public-dev")
        second = schema_drift_dates("public-dev")
        other = schema_drift_dates("other-seed")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), SCHEMA_DRIFT_EVENT_COUNT)
        for sim_date in first:
            self.assertNotEqual(sim_date, START_DATE)
            self.assertEqual(
                scheduled_scenarios(sim_date, "public-dev"),
                (SCENARIO_SCHEMA_DRIFT,),
            )

    def test_drifted_value_is_deterministic_and_bounded(self) -> None:
        self.assertEqual(
            drifted_value("abc12def"),
            drifted_value("abc12def"),
        )
        self.assertNotEqual(drifted_value("abc12def"), drifted_value("zzz99"))
        self.assertTrue(drifted_value("abc12def").startswith("+5511"))
        self.assertEqual(len(drifted_value("abc12def")), 13)

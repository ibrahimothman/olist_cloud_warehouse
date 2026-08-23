from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import MagicMock, patch

from source_simulator.public.clock import DURATION_DAYS, END_DATE, START_DATE, next_sim_date
from source_simulator.public.day import simulate_day, simulate_until_done
from source_simulator.public.runs import run_id_for


def remaining_dates(last_completed: date | None) -> list[date]:
    dates: list[date] = []
    current = last_completed
    while True:
        nxt = next_sim_date(current)
        if nxt is None:
            break
        dates.append(nxt)
        current = nxt
    return dates


class DayLoopTests(unittest.TestCase):
    def test_run_id_is_stable_for_seed_ref(self) -> None:
        self.assertEqual(run_id_for("public-dev"), run_id_for("public-dev"))
        self.assertNotEqual(run_id_for("public-dev"), run_id_for("other"))
        self.assertEqual(len(run_id_for("public-dev")), 32)

    def test_fresh_run_covers_ninety_days(self) -> None:
        dates = remaining_dates(None)
        self.assertEqual(len(dates), DURATION_DAYS)
        self.assertEqual(dates[0], START_DATE)
        self.assertEqual(dates[-1], END_DATE)

    def test_resume_skips_completed_prefix(self) -> None:
        dates = remaining_dates(date(2018, 10, 20))
        self.assertEqual(dates[0], date(2018, 10, 21))
        self.assertEqual(dates[-1], END_DATE)

    def test_completed_run_has_nothing_left(self) -> None:
        self.assertEqual(remaining_dates(END_DATE), [])

    def test_simulate_until_done_stops_after_max_days(self) -> None:
        remaining = [START_DATE, START_DATE.replace(day=19), START_DATE.replace(day=20)]

        def fake_simulate_day(conn, run_id, *, templates=(), customers=()):
            return remaining.pop(0) if remaining else None

        with patch(
            "source_simulator.public.day.load_basket_templates",
            return_value=(),
        ), patch(
            "source_simulator.public.day.load_active_customers",
            return_value=(),
        ), patch(
            "source_simulator.public.day.simulate_day",
            side_effect=fake_simulate_day,
        ) as simulate:
            committed = simulate_until_done(MagicMock(), "run", max_days=1)

        self.assertEqual(committed, 1)
        self.assertEqual(simulate.call_count, 1)

    def test_simulate_day_is_noop_when_completed(self) -> None:
        conn = MagicMock()
        conn.transaction.return_value.__enter__.return_value = None
        conn.transaction.return_value.__exit__.return_value = False

        with patch(
            "source_simulator.public.day.lock_run",
            return_value={
                "status": "completed",
                "last_completed_date": END_DATE,
            },
        ):
            self.assertIsNone(simulate_day(conn, "run"))


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from source_simulator.public.anomalies import apply_sealed_anomalies, validate_sealed_anomalies
from source_simulator.public.clock import START_DATE
from source_simulator.public.day import simulate_day
from source_simulator.private.runner import apply_scheduled_anomalies
from source_simulator.private.validate import scheduled_anomaly_count, validate_anomaly_effects


class AnomalyInfrastructureTests(unittest.TestCase):
    def test_runner_is_noop_without_a_schedule(self) -> None:
        self.assertEqual(
            apply_scheduled_anomalies(
                MagicMock(),
                run_id="run",
                seed_ref="public-dev",
                sim_date=START_DATE,
            ),
            0,
        )
        self.assertEqual(scheduled_anomaly_count("public-dev", START_DATE), 0)

    def test_private_validation_rejects_unexpected_events(self) -> None:
        with patch(
            "source_simulator.private.validate.count_anomaly_events",
            return_value=1,
        ):
            with self.assertRaises(RuntimeError):
                validate_anomaly_effects(
                    MagicMock(),
                    run_id="run",
                    seed_ref="public-dev",
                    sim_date=START_DATE,
                )

    def test_day_runs_sealed_hook_after_public_validate(self) -> None:
        conn = MagicMock()
        conn.transaction.return_value.__enter__.return_value = None
        conn.transaction.return_value.__exit__.return_value = False
        order: list[str] = []

        def track(name: str):
            def _inner(*_args, **_kwargs):
                order.append(name)
                return 0

            return _inner

        with (
            patch(
                "source_simulator.public.day.lock_run",
                return_value={
                    "status": "running",
                    "last_completed_date": None,
                    "seed_ref": "public-dev",
                },
            ),
            patch(
                "source_simulator.public.day.apply_normal_day",
                side_effect=track("normal"),
            ),
            patch(
                "source_simulator.public.day.validate_normal_writes",
                side_effect=track("public_validate"),
            ),
            patch(
                "source_simulator.public.day.apply_sealed_anomalies",
                side_effect=track("anomalies"),
            ),
            patch(
                "source_simulator.public.day.validate_sealed_anomalies",
                side_effect=track("private_validate"),
            ),
            patch(
                "source_simulator.public.day.complete_day",
                side_effect=track("complete"),
            ),
        ):
            self.assertEqual(simulate_day(conn, "run"), START_DATE)

        self.assertEqual(
            order,
            [
                "normal",
                "public_validate",
                "anomalies",
                "private_validate",
                "complete",
            ],
        )

    def test_public_hook_delegates_to_private_runner(self) -> None:
        conn = MagicMock()
        with (
            patch(
                "source_simulator.public.anomalies.validate_anomaly_preconditions"
            ) as pre,
            patch(
                "source_simulator.public.anomalies.apply_scheduled_anomalies",
                return_value=0,
            ) as runner,
            patch(
                "source_simulator.public.anomalies.validate_anomaly_effects"
            ) as post,
        ):
            self.assertEqual(
                apply_sealed_anomalies(
                    conn,
                    run_id="run",
                    seed_ref="public-dev",
                    sim_date=START_DATE,
                ),
                0,
            )
            validate_sealed_anomalies(
                conn,
                run_id="run",
                seed_ref="public-dev",
                sim_date=START_DATE,
            )
            pre.assert_called_once()
            runner.assert_called_once()
            post.assert_called_once()


if __name__ == "__main__":
    unittest.main()

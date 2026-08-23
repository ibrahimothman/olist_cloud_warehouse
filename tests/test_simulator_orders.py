from __future__ import annotations

import unittest
from datetime import datetime, timedelta
from random import Random

from source_simulator.public.clock import START_DATE
from source_simulator.public.orders import (
    daily_order_count,
    rebase_datetime,
    should_create_new_customer,
)
from source_simulator.public.rng import (
    STREAM_NEW_CUSTOMER,
    STREAM_ORDER_COUNT,
    stream_rng,
)


class OrderGenerationTests(unittest.TestCase):
    def test_daily_count_is_stable_and_in_range(self) -> None:
        rng = stream_rng("public-dev", START_DATE, STREAM_ORDER_COUNT)
        first = daily_order_count(rng)
        rng = stream_rng("public-dev", START_DATE, STREAM_ORDER_COUNT)
        second = daily_order_count(rng)
        self.assertEqual(first, second)
        self.assertGreaterEqual(first, 40)
        self.assertLessEqual(first, 60)

        samples = {
            daily_order_count(Random(seed))
            for seed in range(200)
        }
        self.assertTrue(samples <= set(range(40, 61)))

    def test_new_customer_coin_flip_is_stable(self) -> None:
        rng = stream_rng("public-dev", START_DATE, STREAM_NEW_CUSTOMER)
        first = [should_create_new_customer(rng) for _ in range(50)]
        rng = stream_rng("public-dev", START_DATE, STREAM_NEW_CUSTOMER)
        second = [should_create_new_customer(rng) for _ in range(50)]
        self.assertEqual(first, second)

        new_count = sum(
            should_create_new_customer(Random(seed))
            for seed in range(10_000)
        )
        self.assertGreater(new_count, 9_400)
        self.assertLess(new_count, 9_600)

    def test_rebase_keeps_the_original_offset(self) -> None:
        original_purchase = datetime(2018, 1, 1, 10, 0, 0)
        original_event = datetime(2018, 1, 11, 12, 30, 0)
        new_purchase = datetime(2018, 11, 3, 8, 0, 0)
        rebased = rebase_datetime(original_event, original_purchase, new_purchase)
        self.assertEqual(rebased, datetime(2018, 11, 13, 10, 30, 0))

    def test_rebase_uses_default_lag_when_missing(self) -> None:
        purchase = datetime(2018, 11, 3, 8, 0, 0)
        rebased = rebase_datetime(
            None,
            datetime(2018, 1, 1),
            purchase,
            default_lag=timedelta(days=10),
        )
        self.assertEqual(rebased, datetime(2018, 11, 13, 8, 0, 0))


if __name__ == "__main__":
    unittest.main()

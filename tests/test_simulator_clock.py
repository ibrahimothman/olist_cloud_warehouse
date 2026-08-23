from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from source_simulator.public.clock import (
    BASELINE_LOADED_AT,
    DURATION_DAYS,
    END_DATE,
    START_DATE,
    business_datetime,
    extract_cutoff,
    next_sim_date,
    simulated_dates,
    technical_datetime,
)
from source_simulator.public.ids import allocate_id, customer_id, order_id, synthetic_email
from source_simulator.public.rng import (
    STREAM_BASKET,
    STREAM_BACKDATED_SCHEDULE,
    STREAM_BACKFILLED_SCHEDULE,
    STREAM_ORDER_COUNT,
    schedule_rng,
    schedule_seed,
    stream_rng,
    stream_seed,
)


class ClockTests(unittest.TestCase):
    def test_calendar_is_ninety_days(self) -> None:
        dates = simulated_dates()
        self.assertEqual(len(dates), DURATION_DAYS)
        self.assertEqual(dates[0], START_DATE)
        self.assertEqual(dates[-1], END_DATE)

    def test_resume_starts_the_day_after_last_completed(self) -> None:
        self.assertEqual(next_sim_date(None), START_DATE)
        self.assertEqual(next_sim_date(START_DATE), date(2018, 10, 19))
        self.assertIsNone(next_sim_date(END_DATE))

    def test_business_time_is_naive_and_technical_time_is_utc(self) -> None:
        sim_date = date(2018, 11, 1)
        business = business_datetime(sim_date, hour=15, minute=4, second=5)
        technical = technical_datetime(sim_date)
        self.assertEqual(business, datetime(2018, 11, 1, 15, 4, 5))
        self.assertIsNone(business.tzinfo)
        self.assertEqual(technical, datetime(2018, 11, 1, tzinfo=timezone.utc))

    def test_extract_cutoff_is_baseline_then_technical_midnight(self) -> None:
        self.assertEqual(extract_cutoff(None), BASELINE_LOADED_AT)
        self.assertEqual(extract_cutoff(START_DATE), technical_datetime(START_DATE))
        self.assertLess(extract_cutoff(None), extract_cutoff(START_DATE))


class RngTests(unittest.TestCase):
    def test_same_date_and_stream_repeat(self) -> None:
        first = stream_rng("seed-a", START_DATE, STREAM_ORDER_COUNT)
        second = stream_rng("seed-a", START_DATE, STREAM_ORDER_COUNT)
        self.assertEqual([first.random() for _ in range(8)], [second.random() for _ in range(8)])

    def test_streams_and_dates_are_isolated(self) -> None:
        a = stream_seed("seed-a", START_DATE, STREAM_ORDER_COUNT)
        b = stream_seed("seed-a", START_DATE, STREAM_BASKET)
        c = stream_seed("seed-a", date(2018, 10, 19), STREAM_ORDER_COUNT)
        d = stream_seed("seed-b", START_DATE, STREAM_ORDER_COUNT)
        self.assertNotEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertNotEqual(a, d)

    def test_schedule_streams_are_stable_and_isolated(self) -> None:
        first = schedule_rng("seed-a", STREAM_BACKDATED_SCHEDULE)
        second = schedule_rng("seed-a", STREAM_BACKDATED_SCHEDULE)
        self.assertEqual(
            [first.random() for _ in range(8)],
            [second.random() for _ in range(8)],
        )
        self.assertNotEqual(
            schedule_seed("seed-a", STREAM_BACKDATED_SCHEDULE),
            schedule_seed("seed-b", STREAM_BACKDATED_SCHEDULE),
        )
        self.assertNotEqual(
            schedule_seed("seed-a", STREAM_BACKDATED_SCHEDULE),
            stream_seed("seed-a", START_DATE, STREAM_BACKDATED_SCHEDULE),
        )
        self.assertNotEqual(
            schedule_seed("seed-a", STREAM_BACKDATED_SCHEDULE),
            schedule_seed("seed-a", STREAM_BACKFILLED_SCHEDULE),
        )


class IdTests(unittest.TestCase):
    def test_ids_are_stable_32_char_hex(self) -> None:
        first = customer_id("seed-a", START_DATE, 0)
        second = customer_id("seed-a", START_DATE, 0)
        other = order_id("seed-a", START_DATE, 0)
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), 32)
        self.assertTrue(all(char in "0123456789abcdef" for char in first))

    def test_allocate_id_skips_collisions(self) -> None:
        taken = {customer_id("seed-a", START_DATE, 0)}
        allocated, seq = allocate_id(
            "customer",
            "seed-a",
            START_DATE,
            taken.__contains__,
        )
        self.assertEqual(seq, 1)
        self.assertEqual(allocated, customer_id("seed-a", START_DATE, 1))
        self.assertEqual(
            synthetic_email(allocated),
            f"customer_{allocated}@olist.example",
        )


if __name__ == "__main__":
    unittest.main()

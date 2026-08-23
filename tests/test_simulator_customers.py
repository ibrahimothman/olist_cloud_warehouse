from __future__ import annotations

import unittest
from random import Random

from source_simulator.public.clock import START_DATE
from source_simulator.public.customers import (
    daily_address_count,
    daily_delete_count,
    daily_email_count,
    pick_different_location,
    pick_unmutated,
)
from source_simulator.public.ids import corrected_email, synthetic_email
from source_simulator.public.orders import ActiveCustomer
from source_simulator.public.rng import STREAM_ADDRESS, STREAM_DELETE, STREAM_EMAIL, stream_rng

CUSTOMERS = (
    ActiveCustomer("aaa", "01001", "sao paulo", "SP"),
    ActiveCustomer("bbb", "20040", "rio de janeiro", "RJ"),
    ActiveCustomer("ccc", "01001", "sao paulo", "SP"),
)


class CustomerMutationTests(unittest.TestCase):
    def test_daily_address_count_is_stable_and_in_range(self) -> None:
        rng = stream_rng("public-dev", START_DATE, STREAM_ADDRESS)
        first = daily_address_count(rng)
        rng = stream_rng("public-dev", START_DATE, STREAM_ADDRESS)
        second = daily_address_count(rng)
        self.assertEqual(first, second)

        samples = {daily_address_count(Random(seed)) for seed in range(200)}
        self.assertEqual(samples, {1, 2})

    def test_daily_email_and_delete_counts_are_zero_or_one(self) -> None:
        emails = {daily_email_count(Random(seed)) for seed in range(200)}
        deletes = {daily_delete_count(Random(seed)) for seed in range(200)}
        self.assertEqual(emails, {0, 1})
        self.assertEqual(deletes, {0, 1})

        email_hits = sum(daily_email_count(Random(seed)) for seed in range(10_000))
        delete_hits = sum(daily_delete_count(Random(seed)) for seed in range(10_000))
        self.assertGreater(email_hits, 3_000)
        self.assertLess(email_hits, 3_700)
        self.assertGreater(delete_hits, 1_400)
        self.assertLess(delete_hits, 1_900)

    def test_email_and_delete_streams_are_stable(self) -> None:
        email_rng = stream_rng("public-dev", START_DATE, STREAM_EMAIL)
        delete_rng = stream_rng("public-dev", START_DATE, STREAM_DELETE)
        first = (daily_email_count(email_rng), daily_delete_count(delete_rng))
        email_rng = stream_rng("public-dev", START_DATE, STREAM_EMAIL)
        delete_rng = stream_rng("public-dev", START_DATE, STREAM_DELETE)
        second = (daily_email_count(email_rng), daily_delete_count(delete_rng))
        self.assertEqual(first, second)

    def test_corrected_email_differs_from_original(self) -> None:
        customer = "0178b244a5c281fb2ade54038dd4b161"
        original = synthetic_email(customer)
        corrected = corrected_email(customer, START_DATE)
        self.assertNotEqual(original, corrected)
        self.assertEqual(
            corrected,
            f"customer_{customer}_20181018@olist.example",
        )

    def test_pick_unmutated_skips_already_changed_customers(self) -> None:
        chosen = pick_unmutated(Random(0), CUSTOMERS, {"aaa", "ccc"})
        self.assertEqual(chosen.customer_id, "bbb")

    def test_pick_different_location_keeps_tuple_together(self) -> None:
        current = CUSTOMERS[0]
        location = pick_different_location(Random(1), current, CUSTOMERS)
        self.assertEqual(location, ("20040", "rio de janeiro", "RJ"))
        self.assertNotEqual(
            location,
            (current.zip_code_prefix, current.city, current.state),
        )


if __name__ == "__main__":
    unittest.main()

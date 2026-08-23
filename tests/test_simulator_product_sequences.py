from __future__ import annotations

import unittest
from random import Random

from source_simulator.public.planning import after_fact_date, plan_sequence_dates
from source_simulator.public.clock import simulated_dates
from source_simulator.public.product_sequences import (
    HIGH_VOLUME_MIN_ITEMS,
    LONG_TAIL_MAX_ITEMS,
    PRODUCT_SEQUENCE_COUNT,
    choose_sequence_products,
    pick_different_category,
)


class ProductSequencePlanTests(unittest.TestCase):
    def test_pairs_are_unique_and_ordered(self) -> None:
        pairs = plan_sequence_dates(
            Random(1),
            simulated_dates(),
            count=PRODUCT_SEQUENCE_COUNT,
        )
        self.assertEqual(len(pairs), PRODUCT_SEQUENCE_COUNT)
        befores = [before for before, _ in pairs]
        changes = [change for _, change in pairs]
        self.assertEqual(len(set(befores)), PRODUCT_SEQUENCE_COUNT)
        self.assertEqual(len(set(changes)), PRODUCT_SEQUENCE_COUNT)
        calendar = simulated_dates()
        for before, change in pairs:
            self.assertLess(before, change)
            self.assertNotEqual(change, calendar[-1])
            self.assertEqual(after_fact_date(change), calendar[calendar.index(change) + 1])

    def test_pick_different_category_stays_in_existing_values(self) -> None:
        categories = ("cama_mesa_banho", "esporte_lazer", "relogios_presentes")
        for seed in range(20):
            chosen = pick_different_category(
                Random(seed),
                "cama_mesa_banho",
                categories,
            )
            self.assertIn(chosen, categories)
            self.assertNotEqual(chosen, "cama_mesa_banho")

    def test_pick_different_category_requires_an_alternative(self) -> None:
        with self.assertRaises(RuntimeError):
            pick_different_category(Random(0), "only", ("only",))


def _candidates(*volumes: int) -> list[dict]:
    return [
        {
            "product_id": f"p{index:03d}",
            "product_category_name": "cama_mesa_banho",
            "lifetime_items": volume,
        }
        for index, volume in enumerate(volumes)
    ]


class ProductSequenceVolumeMixTests(unittest.TestCase):
    def test_mix_is_one_high_volume_and_the_rest_long_tail(self) -> None:
        candidates = _candidates(
            *([HIGH_VOLUME_MIN_ITEMS + offset for offset in range(10)]
              + [LONG_TAIL_MAX_ITEMS] * 20
              + [20] * 10)
        )
        chosen = choose_sequence_products(Random(3), candidates)
        self.assertEqual(len(chosen), PRODUCT_SEQUENCE_COUNT)
        self.assertEqual(len({row["product_id"] for row in chosen}), PRODUCT_SEQUENCE_COUNT)
        volumes = [row["lifetime_items"] for row in chosen]
        high = [volume for volume in volumes if volume >= HIGH_VOLUME_MIN_ITEMS]
        tail = [volume for volume in volumes if volume <= LONG_TAIL_MAX_ITEMS]
        self.assertEqual(len(high), 1)
        self.assertEqual(len(tail), PRODUCT_SEQUENCE_COUNT - 1)
        self.assertFalse(any(LONG_TAIL_MAX_ITEMS < volume < HIGH_VOLUME_MIN_ITEMS for volume in volumes))

    def test_mix_is_deterministic(self) -> None:
        candidates = _candidates(*([80] * 8 + [3] * 20))
        self.assertEqual(
            choose_sequence_products(Random(4), candidates),
            choose_sequence_products(Random(4), candidates),
        )
        self.assertNotEqual(
            choose_sequence_products(Random(4), candidates),
            choose_sequence_products(Random(5), candidates),
        )

    def test_mix_requires_both_pools(self) -> None:
        with self.assertRaises(RuntimeError):
            choose_sequence_products(Random(0), _candidates(*([3] * 20)))
        with self.assertRaises(RuntimeError):
            choose_sequence_products(Random(0), _candidates(*([80] * 20)))

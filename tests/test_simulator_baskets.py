from __future__ import annotations

import unittest
from datetime import datetime
from decimal import Decimal

import inspect

from source_simulator.public.baskets import (
    INVALID_SHIPPING_LIMIT_ON_OR_AFTER,
    BasketItem,
    BasketTemplate,
    has_invalid_shipping_limit,
    load_basket_templates,
    templates_containing,
)


def _item(*, limit: datetime) -> BasketItem:
    return BasketItem(
        order_item_id=1,
        product_id="p",
        seller_id="s",
        price=Decimal("10.00"),
        freight_value=Decimal("1.00"),
        shipping_limit_date=limit,
    )


class BasketTemplateTests(unittest.TestCase):
    def test_valid_limits_are_eligible(self) -> None:
        items = (
            _item(limit=datetime(2018, 8, 1, 10, 0, 0)),
            _item(limit=datetime(2018, 8, 3, 10, 0, 0)),
        )
        self.assertFalse(has_invalid_shipping_limit(items))

    def test_2020_limit_excludes_the_whole_basket(self) -> None:
        items = (
            _item(limit=datetime(2017, 5, 23, 22, 28, 36)),
            _item(limit=datetime(2020, 4, 9, 22, 35, 8)),
        )
        self.assertTrue(has_invalid_shipping_limit(items))
        self.assertEqual(INVALID_SHIPPING_LIMIT_ON_OR_AFTER, datetime(2020, 1, 1))

    def test_templates_containing_keeps_matching_baskets(self) -> None:
        matching = BasketTemplate(
            order_id="a",
            purchase_timestamp=datetime(2018, 1, 1),
            estimated_delivery_date=None,
            items=(_item(limit=datetime(2018, 8, 1)),),
        )
        other_item = BasketItem(
            order_item_id=1,
            product_id="other",
            seller_id="s",
            price=Decimal("10.00"),
            freight_value=Decimal("1.00"),
            shipping_limit_date=datetime(2018, 8, 1),
        )
        other = BasketTemplate(
            order_id="b",
            purchase_timestamp=datetime(2018, 1, 2),
            estimated_delivery_date=None,
            items=(other_item,),
        )
        found = templates_containing((matching, other), "p")
        self.assertEqual(found, (matching,))

    def test_template_query_is_locked_to_day0(self) -> None:
        source = inspect.getsource(load_basket_templates)
        self.assertIn("created_at", source)
        self.assertIn("BASELINE_LOADED_AT", source)


if __name__ == "__main__":
    unittest.main()

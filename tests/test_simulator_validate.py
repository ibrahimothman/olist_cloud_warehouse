from __future__ import annotations

import unittest

from source_simulator.public.validate import load_named_queries, parse_named_queries


SAMPLE = """
-- header
-- name: first
SELECT 1
WHERE false;

-- name: second
SELECT 2
FROM dual
"""


class ValidateParseTests(unittest.TestCase):
    def test_parse_named_queries(self) -> None:
        checks = parse_named_queries(SAMPLE)
        self.assertEqual([name for name, _ in checks], ["first", "second"])
        self.assertIn("SELECT 1", checks[0][1])
        self.assertNotIn(";", checks[0][1])

    def test_sql_file_has_expected_checks(self) -> None:
        names = [name for name, query in load_named_queries()]
        self.assertEqual(
            names,
            [
                "new_orders_exist",
                "new_customers_exist",
                "unique_new_order_ids",
                "unique_new_customer_ids",
                "new_orders_have_active_customers",
                "new_items_have_valid_keys",
                "new_orders_have_items",
                "new_item_ids_contiguous",
                "new_order_shipping_matches_customer",
                "new_orders_remain_created",
                "milestone_timestamps_ordered",
                "terminal_orders_not_advanced",
                "address_fields_updated_together",
            ],
        )
        for name, query in load_named_queries():
            self.assertTrue(query, name)
            self.assertTrue(
                "%(run_id)s" in query
                or "%(sim_date)s" in query
                or "%(technical)s" in query,
                name,
            )


if __name__ == "__main__":
    unittest.main()

-- Normal-path checks for one simulated day.
-- Executed in-txn by source_simulator.public.validate.
-- Each named query must return 0 rows.
-- Parameters: run_id text, sim_date date, technical timestamptz

-- name: new_orders_exist
SELECT g.order_id
FROM simulator_control.generated_orders g
LEFT JOIN ops_olist.orders o ON o.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND o.order_id IS NULL;

-- name: new_customers_exist
SELECT g.customer_id
FROM simulator_control.generated_customers g
LEFT JOIN ops_olist.customers c ON c.customer_id = g.customer_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND c.customer_id IS NULL;

-- name: unique_new_order_ids
SELECT g.order_id
FROM simulator_control.generated_orders g
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
GROUP BY g.order_id
HAVING count(*) > 1;

-- name: unique_new_customer_ids
SELECT g.customer_id
FROM simulator_control.generated_customers g
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
GROUP BY g.customer_id
HAVING count(*) > 1;

-- name: new_orders_have_active_customers
SELECT o.order_id
FROM simulator_control.generated_orders g
JOIN ops_olist.orders o ON o.order_id = g.order_id
LEFT JOIN ops_olist.customers c ON c.customer_id = o.customer_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND (
    o.customer_id IS NULL
    OR c.customer_id IS NULL
    OR c.is_deleted
  );

-- name: new_items_have_valid_keys
SELECT i.order_id, i.order_item_id
FROM simulator_control.generated_orders g
JOIN ops_olist.order_items i ON i.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND (
    NOT EXISTS (
        SELECT 1 FROM ops_olist.orders o WHERE o.order_id = i.order_id
    )
    OR NOT EXISTS (
        SELECT 1 FROM ops_olist.products p WHERE p.product_id = i.product_id
    )
    OR NOT EXISTS (
        SELECT 1 FROM ops_olist.sellers s WHERE s.seller_id = i.seller_id
    )
  );

-- name: new_orders_have_items
SELECT g.order_id
FROM simulator_control.generated_orders g
LEFT JOIN ops_olist.order_items i ON i.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND i.order_id IS NULL;

-- name: new_item_ids_contiguous
WITH today_items AS (
    SELECT i.order_id, i.order_item_id
    FROM simulator_control.generated_orders g
    JOIN ops_olist.order_items i ON i.order_id = g.order_id
    WHERE g.run_id = %(run_id)s
      AND g.sim_created_date = %(sim_date)s
),
bounds AS (
    SELECT
        order_id,
        min(order_item_id) AS first_item,
        max(order_item_id) AS last_item,
        count(*) AS item_count
    FROM today_items
    GROUP BY order_id
)
SELECT order_id
FROM bounds
WHERE first_item <> 1
   OR last_item <> item_count;

-- name: new_order_shipping_matches_customer
SELECT o.order_id
FROM simulator_control.generated_orders g
JOIN ops_olist.orders o ON o.order_id = g.order_id
JOIN ops_olist.customers c ON c.customer_id = o.customer_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND (
    o.shipping_zip_code_prefix IS DISTINCT FROM c.zip_code_prefix
    OR o.shipping_city IS DISTINCT FROM c.city
    OR o.shipping_state IS DISTINCT FROM c.state
  );

-- name: new_orders_remain_created
SELECT o.order_id
FROM simulator_control.generated_orders g
JOIN ops_olist.orders o ON o.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND g.sim_created_date = %(sim_date)s
  AND o.order_status <> 'created';

-- name: milestone_timestamps_ordered
SELECT o.order_id
FROM simulator_control.generated_orders g
JOIN ops_olist.orders o ON o.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND (
    (
        o.order_approved_at IS NOT NULL
        AND o.order_approved_at < o.order_purchase_timestamp
    )
    OR (
        o.order_delivered_carrier_date IS NOT NULL
        AND o.order_approved_at IS NOT NULL
        AND o.order_delivered_carrier_date < o.order_approved_at
    )
    OR (
        o.order_delivered_customer_date IS NOT NULL
        AND o.order_delivered_carrier_date IS NOT NULL
        AND o.order_delivered_customer_date < o.order_delivered_carrier_date
    )
    OR (o.order_status = 'created' AND o.order_approved_at IS NOT NULL)
    OR (
        o.order_status IN (
            'approved', 'invoiced', 'processing', 'shipped', 'delivered', 'unavailable'
        )
        AND o.order_approved_at IS NULL
    )
    OR (
        o.order_status IN ('shipped', 'delivered')
        AND o.order_delivered_carrier_date IS NULL
    )
    OR (
        o.order_status = 'delivered'
        AND o.order_delivered_customer_date IS NULL
    )
    OR (
        o.order_status = 'canceled'
        AND o.order_approved_at IS NOT NULL
    )
    OR (
        o.order_status = 'unavailable'
        AND (
            o.order_approved_at IS NULL
            OR o.order_delivered_carrier_date IS NOT NULL
        )
    )
  );

-- name: terminal_orders_not_advanced
SELECT o.order_id
FROM simulator_control.generated_orders g
JOIN ops_olist.orders o ON o.order_id = g.order_id
WHERE g.run_id = %(run_id)s
  AND o.updated_at = %(technical)s
  AND (
    (
        o.order_status = 'delivered'
        AND o.order_delivered_customer_date::date IS DISTINCT FROM %(sim_date)s
    )
    OR (
        o.order_status = 'canceled'
        AND g.sim_created_date <> %(sim_date)s
        AND o.order_approved_at IS NOT NULL
    )
  );

-- name: address_fields_updated_together
SELECT c.customer_id
FROM ops_olist.customers c
WHERE c.address_effective_at::date = %(sim_date)s
  AND (
    c.zip_code_prefix IS NULL
    OR c.city IS NULL
    OR c.state IS NULL
    OR btrim(c.zip_code_prefix) = ''
    OR btrim(c.city) = ''
    OR btrim(c.state) = ''
  );

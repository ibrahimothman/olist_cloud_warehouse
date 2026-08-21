-- Reconcile ops_olist baseline against raw_olist.
-- Violation queries should return 0. Known-imperfection queries should not.
--   -v baseline_loaded_at="'2018-10-18 00:00:00+00'"

-- Expected counts
SELECT
    (SELECT count(*) FROM ops_olist.customers) AS customers,      -- 96096
    (SELECT count(*) FROM ops_olist.orders) AS orders,            -- 99441
    (SELECT count(*) FROM ops_olist.order_items) AS order_items,  -- 112650
    (SELECT count(*) FROM ops_olist.products) AS products,        -- 32951
    (SELECT count(*) FROM ops_olist.sellers) AS sellers;          -- 3095

-- All rows mapped: raw keys present in ops, no extras
SELECT 'customers_missing_from_ops' AS check_name, count(*) AS violations
FROM (SELECT DISTINCT customer_unique_id FROM raw_olist.customers) r
LEFT JOIN ops_olist.customers o ON o.customer_id = r.customer_unique_id
WHERE o.customer_id IS NULL
UNION ALL
SELECT 'customers_extra_in_ops', count(*)
FROM ops_olist.customers o
LEFT JOIN (SELECT DISTINCT customer_unique_id FROM raw_olist.customers) r
  ON r.customer_unique_id = o.customer_id
WHERE r.customer_unique_id IS NULL
UNION ALL
SELECT 'orders_missing_from_ops', count(*)
FROM raw_olist.orders r
LEFT JOIN ops_olist.orders o ON o.order_id = r.order_id
WHERE o.order_id IS NULL
UNION ALL
SELECT 'orders_extra_in_ops', count(*)
FROM ops_olist.orders o
LEFT JOIN raw_olist.orders r ON r.order_id = o.order_id
WHERE r.order_id IS NULL
UNION ALL
SELECT 'order_items_missing_from_ops', count(*)
FROM raw_olist.order_items r
LEFT JOIN ops_olist.order_items o
  ON o.order_id = r.order_id AND o.order_item_id = r.order_item_id
WHERE o.order_id IS NULL
UNION ALL
SELECT 'order_items_extra_in_ops', count(*)
FROM ops_olist.order_items o
LEFT JOIN raw_olist.order_items r
  ON r.order_id = o.order_id AND r.order_item_id = o.order_item_id
WHERE r.order_id IS NULL
UNION ALL
SELECT 'products_missing_from_ops', count(*)
FROM raw_olist.products r
LEFT JOIN ops_olist.products o ON o.product_id = r.product_id
WHERE o.product_id IS NULL
UNION ALL
SELECT 'products_extra_in_ops', count(*)
FROM ops_olist.products o
LEFT JOIN raw_olist.products r ON r.product_id = o.product_id
WHERE r.product_id IS NULL
UNION ALL
SELECT 'sellers_missing_from_ops', count(*)
FROM raw_olist.sellers r
LEFT JOIN ops_olist.sellers o ON o.seller_id = r.seller_id
WHERE o.seller_id IS NULL
UNION ALL
SELECT 'sellers_extra_in_ops', count(*)
FROM ops_olist.sellers o
LEFT JOIN raw_olist.sellers r ON r.seller_id = o.seller_id
WHERE r.seller_id IS NULL;

-- Soft-delete starts inactive
SELECT 'soft_delete_active' AS check_name, count(*) AS violations
FROM (
    SELECT customer_id FROM ops_olist.customers WHERE is_deleted OR deleted_at IS NOT NULL
    UNION ALL
    SELECT order_id FROM ops_olist.orders WHERE is_deleted OR deleted_at IS NOT NULL
    UNION ALL
    SELECT order_id FROM ops_olist.order_items WHERE is_deleted OR deleted_at IS NOT NULL
    UNION ALL
    SELECT product_id FROM ops_olist.products WHERE is_deleted OR deleted_at IS NOT NULL
    UNION ALL
    SELECT seller_id FROM ops_olist.sellers WHERE is_deleted OR deleted_at IS NOT NULL
);

-- -- Technical timestamps equal the baseline-load timestamp
SELECT 'created_or_updated_not_baseline' AS check_name, count(*) AS violations
FROM (
    SELECT customer_id FROM ops_olist.customers
    WHERE created_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
       OR updated_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
    UNION ALL
    SELECT order_id FROM ops_olist.orders
    WHERE created_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
       OR updated_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
    UNION ALL
    SELECT order_id FROM ops_olist.order_items
    WHERE created_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
       OR updated_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
    UNION ALL
    SELECT product_id FROM ops_olist.products
    WHERE created_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
       OR updated_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
    UNION ALL
    SELECT seller_id FROM ops_olist.sellers
    WHERE created_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
       OR updated_at IS DISTINCT FROM :baseline_loaded_at::timestamptz
);

-- -- Every order mapped to the correct persistent customer
SELECT 'order_customer_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.orders o
JOIN raw_olist.orders ro ON ro.order_id = o.order_id
JOIN raw_olist.customers rc ON rc.customer_id = ro.customer_id
WHERE o.customer_id IS DISTINCT FROM rc.customer_unique_id;

-- -- Every order retained its original shipping address
SELECT 'order_shipping_address_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.orders o
JOIN raw_olist.orders ro ON ro.order_id = o.order_id
JOIN raw_olist.customers rc ON rc.customer_id = ro.customer_id
WHERE o.shipping_zip_code_prefix IS DISTINCT FROM rc.customer_zip_code_prefix
   OR o.shipping_city IS DISTINCT FROM rc.customer_city
   OR o.shipping_state IS DISTINCT FROM rc.customer_state;

-- -- Business timestamps were not rewritten
SELECT 'order_business_timestamp_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.orders o
JOIN raw_olist.orders r ON r.order_id = o.order_id
WHERE o.order_status IS DISTINCT FROM r.order_status
   OR o.order_purchase_timestamp IS DISTINCT FROM r.order_purchase_timestamp
   OR o.order_approved_at IS DISTINCT FROM r.order_approved_at
   OR o.order_delivered_carrier_date IS DISTINCT FROM r.order_delivered_carrier_date
   OR o.order_delivered_customer_date IS DISTINCT FROM r.order_delivered_customer_date
   OR o.order_estimated_delivery_date IS DISTINCT FROM r.order_estimated_delivery_date;

-- -- Item values were not silently standardized
SELECT 'order_item_value_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.order_items o
JOIN raw_olist.order_items r
  ON r.order_id = o.order_id AND r.order_item_id = o.order_item_id
WHERE o.product_id IS DISTINCT FROM r.product_id
   OR o.seller_id IS DISTINCT FROM r.seller_id
   OR o.price IS DISTINCT FROM r.price
   OR o.freight_value IS DISTINCT FROM r.freight_value
   OR o.shipping_limit_date IS DISTINCT FROM r.shipping_limit_date;

-- -- Product measurements/categories were copied, not cleaned
SELECT 'product_value_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.products o
JOIN raw_olist.products r ON r.product_id = o.product_id
WHERE o.product_category_name IS DISTINCT FROM r.product_category_name
   OR o.product_name_length IS DISTINCT FROM r.product_name_lenght
   OR o.product_description_length IS DISTINCT FROM r.product_description_lenght
   OR o.product_photos_qty IS DISTINCT FROM r.product_photos_qty
   OR o.product_weight_g IS DISTINCT FROM r.product_weight_g
   OR o.product_length_cm IS DISTINCT FROM r.product_length_cm
   OR o.product_height_cm IS DISTINCT FROM r.product_height_cm
   OR o.product_width_cm IS DISTINCT FROM r.product_width_cm;

-- -- Seller locations were copied, not cleaned
SELECT 'seller_value_mismatch' AS check_name, count(*) AS violations
FROM ops_olist.sellers o
JOIN raw_olist.sellers r ON r.seller_id = o.seller_id
WHERE o.seller_zip_code_prefix IS DISTINCT FROM r.seller_zip_code_prefix
   OR o.seller_city IS DISTINCT FROM r.seller_city
   OR o.seller_state IS DISTINCT FROM r.seller_state;

-- -- Latest-address rule for a known mover
SELECT city, state, zip_code_prefix, address_effective_at
FROM ops_olist.customers
WHERE customer_id = '0178b244a5c281fb2ade54038dd4b161';
-- -- expected: novo horizonte, SP, 14960, 2018-07-28 ...

-- -- Original shipping address vs current customer profile
SELECT o.shipping_city, c.city AS current_profile_city
FROM ops_olist.orders o
JOIN ops_olist.customers c ON c.customer_id = o.customer_id
WHERE o.order_id = 'a72698cb5818851e1f19815692cf256b';
-- -- expected: guaratingueta vs novo horizonte

-- -- Known raw imperfections still observable
SELECT 'products_missing_category' AS check_name, count(*) AS observed  -- 610
FROM ops_olist.products
WHERE product_category_name IS NULL OR btrim(product_category_name) = ''
UNION ALL
SELECT 'products_zero_weight', count(*)  -- 4
FROM ops_olist.products
WHERE product_weight_g = 0
UNION ALL
SELECT 'items_with_2020_shipping_limit', count(*)  -- 4
FROM ops_olist.order_items
WHERE shipping_limit_date >= timestamp '2020-01-01'
UNION ALL
SELECT 'orders_without_items', count(*)  -- 775
FROM ops_olist.orders o
LEFT JOIN ops_olist.order_items i ON i.order_id = o.order_id
WHERE i.order_id IS NULL
UNION ALL
SELECT 'sellers_with_noncanonical_city', count(*)  -- > 0
FROM ops_olist.sellers
WHERE seller_city ~ '\s{2,}'
   OR seller_city ~ '[0-9@/]'
   OR seller_city LIKE '%,%';

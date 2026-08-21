-- Target grain: one row per customer_unique_id

DROP TABLE IF EXISTS ops_olist.customers;

CREATE TABLE ops_olist.customers (
    customer_id text PRIMARY KEY,
    email text,
    zip_code_prefix text,
    city text,
    state text,
    address_effective_at timestamp NOT NULL,
    is_deleted boolean NOT NULL,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);

INSERT INTO ops_olist.customers (
    customer_id,
    email,
    zip_code_prefix,
    city,
    state,
    address_effective_at,
    is_deleted,
    deleted_at,
    created_at,
    updated_at
)
SELECT DISTINCT ON (c.customer_unique_id)
    c.customer_unique_id,
    'customer_' || c.customer_unique_id || '@olist.example' AS email,
    c.customer_zip_code_prefix,
    c.customer_city,
    c.customer_state,
    o.order_purchase_timestamp,
    false,
    NULL,
    :baseline_loaded_at,
    :baseline_loaded_at
FROM raw_olist.orders o 
JOIN raw_olist.customers c 
ON o.customer_id = c.customer_id
ORDER BY 
    c.customer_unique_id,
    o.order_purchase_timestamp desc,
    o.order_id desc;


SELECT count(*) FROM ops_olist.customers;
-- 96096

SELECT count(*) FROM ops_olist.customers WHERE is_deleted OR deleted_at IS NOT NULL;
-- 0

SELECT city, state, zip_code_prefix, address_effective_at
FROM ops_olist.customers
WHERE customer_id = '0178b244a5c281fb2ade54038dd4b161';
-- novo horizonte, SP, 14960, 2018-07-28 …


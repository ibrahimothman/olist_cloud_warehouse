DROP TABLE IF EXISTS ops_olist.orders;

CREATE TABLE ops_olist.orders (
    order_id text PRIMARY KEY,
    customer_id text,
    order_status text NOT NULL,
    shipping_zip_code_prefix text,
    shipping_city text,
    shipping_state text,
    order_purchase_timestamp timestamp NOT NULL,
    order_approved_at timestamp,
    order_delivered_carrier_date timestamp,
    order_delivered_customer_date timestamp,
    order_estimated_delivery_date timestamp,
    is_deleted boolean NOT NULL,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,

    FOREIGN KEY (customer_id) REFERENCES ops_olist.customers(customer_id) ON DELETE SET NULL
);

INSERT INTO ops_olist.orders (
    order_id,
    customer_id,
    order_status,
    shipping_zip_code_prefix,
    shipping_city,
    shipping_state,
    order_purchase_timestamp,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date,
    is_deleted,
    deleted_at,
    created_at,
    updated_at
)
SELECT
    o.order_id,
    c.customer_unique_id,
    o.order_status,
    c.customer_zip_code_prefix,
    c.customer_city,
    c.customer_state,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    false,
    NULL,
    :baseline_loaded_at,
    :baseline_loaded_at
FROM raw_olist.orders o
JOIN raw_olist.customers c
ON o.customer_id = c.customer_id;

SELECT count(*) FROM ops_olist.orders;
-- 99441

-- original shipping address, not the collapsed customer profile
SELECT o.shipping_city, c.city AS current_profile_city
FROM ops_olist.orders o
JOIN ops_olist.customers c ON c.customer_id = o.customer_id
WHERE o.order_id = 'a72698cb5818851e1f19815692cf256b';
-- shipping_city = guaratingueta
-- current_profile_city = novo horizonte

SELECT count(*) FROM ops_olist.orders o
LEFT JOIN ops_olist.customers c ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
-- 0
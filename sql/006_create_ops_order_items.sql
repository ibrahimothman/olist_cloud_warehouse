DROP TABLE IF EXISTS ops_olist.order_items;

CREATE TABLE ops_olist.order_items (
    order_id text,
    order_item_id integer,
    product_id text,
    seller_id text,
    shipping_limit_date timestamp NOT NULL,
    price numeric NOT NULL,
    freight_value numeric NOT NULL,
    is_deleted boolean NOT NULL,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,

    PRIMARY KEY (order_id, order_item_id),

    FOREIGN KEY (order_id) REFERENCES ops_olist.orders(order_id),
    FOREIGN KEY (product_id) REFERENCES ops_olist.products(product_id),
    FOREIGN KEY (seller_id) REFERENCES ops_olist.sellers(seller_id)
);

INSERT INTO ops_olist.order_items (
    order_item_id,
    order_id,
    product_id,
    seller_id,
    shipping_limit_date,
    price,
    freight_value,
    is_deleted,
    deleted_at,
    created_at,
    updated_at
)   
SELECT
    oi.order_item_id,
    oi.order_id,
    oi.product_id,
    oi.seller_id,
    oi.shipping_limit_date,
    oi.price,
    oi.freight_value,
    false,
    NULL,
    :baseline_loaded_at,
    :baseline_loaded_at
FROM raw_olist.order_items oi;


SELECT count(*) FROM ops_olist.order_items;
-- 112650

SELECT count(*) FROM ops_olist.order_items
WHERE shipping_limit_date >= '2020-01-01';
-- 4

SELECT count(*) FROM (
    SELECT order_id, order_item_id
    FROM ops_olist.order_items
    GROUP BY 1, 2
    HAVING count(*) > 1
) t;
-- 0
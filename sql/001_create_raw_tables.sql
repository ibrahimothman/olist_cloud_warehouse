CREATE SCHEMA IF NOT EXISTS raw_olist;

DROP TABLE IF EXISTS raw_olist.product_category_name_translation;
DROP TABLE IF EXISTS raw_olist.order_reviews;
DROP TABLE IF EXISTS raw_olist.order_payments;
DROP TABLE IF EXISTS raw_olist.order_items;
DROP TABLE IF EXISTS raw_olist.orders;
DROP TABLE IF EXISTS raw_olist.geolocation;
DROP TABLE IF EXISTS raw_olist.sellers;
DROP TABLE IF EXISTS raw_olist.products;
DROP TABLE IF EXISTS raw_olist.customers;

CREATE TABLE raw_olist.customers (
    customer_id text,
    customer_unique_id text,
    customer_zip_code_prefix text,
    customer_city text,
    customer_state text
);

CREATE TABLE raw_olist.geolocation (
    geolocation_zip_code_prefix text,
    geolocation_lat double precision,
    geolocation_lng double precision,
    geolocation_city text,
    geolocation_state text
);

CREATE TABLE raw_olist.orders (
    order_id text,
    customer_id text,
    order_status text,
    order_purchase_timestamp timestamp,
    order_approved_at timestamp,
    order_delivered_carrier_date timestamp,
    order_delivered_customer_date timestamp,
    order_estimated_delivery_date timestamp
);

CREATE TABLE raw_olist.order_items (
    order_id text,
    order_item_id integer,
    product_id text,
    seller_id text,
    shipping_limit_date timestamp,
    price numeric,
    freight_value numeric
);

CREATE TABLE raw_olist.order_payments (
    order_id text,
    payment_sequential integer,
    payment_type text,
    payment_installments integer,
    payment_value numeric
);

CREATE TABLE raw_olist.order_reviews (
    review_id text,
    order_id text,
    review_score integer,
    review_comment_title text,
    review_comment_message text,
    review_creation_date timestamp,
    review_answer_timestamp timestamp
);

CREATE TABLE raw_olist.products (
    product_id text,
    product_category_name text,
    product_name_lenght numeric,
    product_description_lenght numeric,
    product_photos_qty numeric,
    product_weight_g numeric,
    product_length_cm numeric,
    product_height_cm numeric,
    product_width_cm numeric
);

CREATE TABLE raw_olist.sellers (
    seller_id text,
    seller_zip_code_prefix text,
    seller_city text,
    seller_state text
);

CREATE TABLE raw_olist.product_category_name_translation (
    product_category_name text,
    product_category_name_english text
);

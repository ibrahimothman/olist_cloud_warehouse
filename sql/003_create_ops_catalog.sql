-- Independent catalog copies: products and sellers

-- Products
DROP TABLE IF EXISTS ops_olist.products;

CREATE TABLE ops_olist.products (
    product_id text PRIMARY KEY,
    product_category_name text,
    product_name_length numeric,
    product_description_length numeric,
    product_photos_qty numeric,
    product_weight_g numeric,
    product_length_cm numeric,
    product_height_cm numeric,
    product_width_cm numeric,
    is_deleted boolean NOT NULL,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL 
);

INSERT INTO ops_olist.products (
    product_id,
    product_category_name,
    product_name_length,
    product_description_length,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    is_deleted,
    deleted_at,
    created_at,
    updated_at
)
SELECT
    product_id,
    product_category_name,
    product_name_lenght,
    product_description_lenght,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    false,
    NULL,
    :baseline_loaded_at,
    :baseline_loaded_at
FROM raw_olist.products;

-- Sellers
DROP TABLE IF EXISTS ops_olist.sellers;

CREATE TABLE ops_olist.sellers (
    seller_id text PRIMARY KEY,
    seller_zip_code_prefix text,
    seller_city text,
    seller_state text,
    is_deleted boolean NOT NULL,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);

INSERT INTO ops_olist.sellers (
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state,
    is_deleted,
    deleted_at,
    created_at,
    updated_at
)
SELECT
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state,
    false,
    NULL,
    :baseline_loaded_at,
    :baseline_loaded_at
FROM raw_olist.sellers;


SELECT count(*) FROM ops_olist.products;  -- 32951
SELECT count(*) FROM ops_olist.sellers;   -- 3095
SELECT count(*) FROM ops_olist.products WHERE is_deleted OR deleted_at IS NOT NULL;
SELECT count(*) FROM ops_olist.products WHERE created_at <> timestamptz '2018-10-17 23:59:59+00';
SELECT count(*) FROM ops_olist.products WHERE product_category_name IS NULL;  -- 610
SELECT count(*) FROM ops_olist.products WHERE product_weight_g = 0;          -- 4
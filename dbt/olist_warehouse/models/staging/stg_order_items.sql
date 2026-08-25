SELECT
    order_id,
    order_item_id,
    product_id,
    seller_id,

    shipping_limit_date,

    price,
    freight_value,

    is_deleted,
    deleted_at,

    created_at,
    updated_at,

    _dlt_load_id as _ingestion_load_id,
    _dlt_id as _ingestion_row_id

FROM {{ source('landing', 'order_items') }}
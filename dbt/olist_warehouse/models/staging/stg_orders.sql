SELECT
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
    updated_at,

    _dlt_load_id as _ingestion_load_id,
    _dlt_id as _ingestion_row_id

FROM {{ source('landing', 'orders') }}
SELECT 
    product_id,
    product_category_name,

    CAST(product_name_length AS int64) AS product_name_length,
    CAST(product_description_length AS int64) AS product_description_length,
    CAST(product_photos_qty AS int64) AS product_photos_qty,
    CAST(product_weight_g AS int64) AS product_weight_g,
    CAST(product_length_cm AS int64) AS product_length_cm,
    CAST(product_height_cm AS int64) AS product_height_cm,
    CAST(product_width_cm AS int64) AS product_width_cm,

    is_deleted,
    deleted_at,

    created_at,
    updated_at,

    _dlt_load_id AS _ingestion_load_id,
    _dlt_id AS _ingestion_row_id

FROM {{ source('landing', 'products') }}


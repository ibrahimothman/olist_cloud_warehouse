SELECT
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state,

    is_deleted,
    deleted_at,

    created_at,
    updated_at,

    _dlt_load_id as _ingestion_load_id,
    _dlt_id as _ingestion_row_id

FROM {{ source('landing', 'sellers') }}

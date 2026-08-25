SELECT 
    customer_id,
    email,
    zip_code_prefix,
    city,
    state,

    address_effective_at,

    is_deleted,
    deleted_at,
        
    created_at,
    updated_at,

    _dlt_load_id AS _ingestion_load_id,
    _dlt_id AS _ingestion_row_id

FROM {{ source('landing', 'customers') }}
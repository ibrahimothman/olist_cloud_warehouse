select
    {{ dbt_utils.generate_surrogate_key(['seller_id']) }} as seller_key,

    seller_id,

    seller_zip_code_prefix,
    seller_city,
    seller_state,

    created_at as source_created_at,
    updated_at as source_updated_at,

    is_deleted,
    deleted_at

from {{ ref('stg_sellers') }}

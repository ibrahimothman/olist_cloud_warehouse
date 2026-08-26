{{ config(
    materialized = 'view'
) }}

select
    as customer_key,
    customer_id,

    email,
    zip_code_prefix,
    city,
    state,

    address_effective_at,

    source_created_at,
    source_updated_at,

    is_deleted,
    deleted_at,

from {{ ref('dim_customer') }}
where is_current
select
    {{ dbt_utils.generate_surrogate_key([
        'customer_id',
        'dbt_valid_from'
    ]) }} as customer_key,

    customer_id,

    email,
    zip_code_prefix,
    city,
    state,

    address_effective_at,

    created_at as source_created_at,
    updated_at as source_updated_at,

    is_deleted,
    deleted_at,

    dbt_valid_from as system_valid_from,
    dbt_valid_to as system_valid_to,

    dbt_valid_to is null as is_current

from {{ ref('snap_customers') }}
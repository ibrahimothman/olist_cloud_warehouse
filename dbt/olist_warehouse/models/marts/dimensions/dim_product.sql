select 
    {{ dbt_utils.generate_surrogate_key([
        'product_id',
        'dbt_valid_from'
    ]) }} as product_key,

    product_id,

    product_category_name,
    product_name_lenght,
    product_description_lenght,
    product_photos_qty,
    product_weight_g,
    product_length_cm,

    created_at as source_created_at,
    updated_at as source_updated_at,

    is_deleted,
    deleted_at,

    dbt_valid_from as system_valid_from,
    dbt_valid_to as system_valid_to,

    dbt_valid_to is null as is_current

from {{ ref('snap_products') }}
{{ config(
    materialized = 'view'
) }}

select 
    product_key,
    product_id,

    product_category_name,
    product_name_lenght,
    product_description_lenght,
    product_photos_qty,
    product_weight_g,
    product_length_cm,

    source_created_at,
    source_updated_at,

    is_deleted,
    deleted_at,

from {{ ref('dim_product') }}
where is_current
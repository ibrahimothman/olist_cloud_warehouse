select 
    product_id,
    product_key,
    system_valid_from,
    system_valid_to

from {{ ref('dim_product') }}

qualify 
    lead(system_valid_from) over w is not null
    and (
        system_valid_to is null
        or system_valid_to <> lead(system_valid_from) over w
    )

window w as (
    partition by product_id
    order by system_valid_from
)

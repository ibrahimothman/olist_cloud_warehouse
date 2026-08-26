select 
    customer_id,
    customer_key,
    system_valid_from,
    system_valid_to

from {{ ref('dim_customer') }}

qualify 
    lead(system_valid_from) over w is not null
    and (
        system_valid_to is null
        or system_valid_to <> lead(system_valid_from) over w
    )

window w as (
    partition by customer_id
    order by system_valid_from
)

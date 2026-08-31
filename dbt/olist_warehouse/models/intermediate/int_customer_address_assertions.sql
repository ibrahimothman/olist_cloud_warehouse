-- Grain: one row per customer address assertion we observed
with source as (
    select
        customer_id,
        
        city,
        state,
        zip_code_prefix,
        address_effective_at,

        system_valid_from,
        system_valid_to,

    from {{ ref('int_customer_system_history') }}

),

lagged as (
    select
        *,
        lag(city) over (
            partition by customer_id 
            order by system_valid_from
        ) as previous_city,
        lag(state) over (
            partition by customer_id 
            order by system_valid_from
        ) as previous_state,
        lag(zip_code_prefix) over (
            partition by customer_id 
            order by system_valid_from
        ) as previous_zip_code_prefix,
        lag(address_effective_at) over (
            partition by customer_id 
            order by system_valid_from
        ) as previous_address_effective_at,

        lag(system_valid_from) over (
            partition by customer_id 
            order by system_valid_from
        ) as previous_system_valid_from,
    from source
),

filtered_assertions as (
    select
        customer_id,
        city,
        state,
        zip_code_prefix,
        address_effective_at,
        system_valid_from,

    
    from lagged
    where 
        previous_system_valid_from is null
        or city is distinct from previous_city
        or state is distinct from previous_state
        or zip_code_prefix is distinct from previous_zip_code_prefix
        or address_effective_at is distinct from previous_address_effective_at
),

with_system_intervals as (
    select 
        *,
        lead(system_valid_from) over (
            partition by customer_id 
            order by system_valid_from
        ) as system_valid_to,
    from filtered_assertions
)

select 
    c.customer_key,
    s.customer_id,
    s.city,
    s.state,
    s.zip_code_prefix,
    s.address_effective_at,
    s.system_valid_from,
    s.system_valid_to,
from with_system_intervals s
left join {{ ref('dim_customer') }} c
    on s.customer_id = c.customer_id



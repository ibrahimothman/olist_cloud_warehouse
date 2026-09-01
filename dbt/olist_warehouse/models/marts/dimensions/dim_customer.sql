with observed as (
    select customer_id 
    from {{ ref('stg_orders') }}
    where customer_id is not null

    union distinct

    select customer_id 
    from {{ ref('stg_customers') }}
    where customer_id is not null
),
customers as (
    select
        *
    from {{ ref('stg_customers') }}
)

select
    {{ dbt_utils.generate_surrogate_key([
        'o.customer_id',
    ]) }} as customer_key,

    o.customer_id,

    c.email,
    c.zip_code_prefix,
    c.city,
    c.state,

    c.customer_id is null as is_inferred

from observed o 
left join customers c 
    on o.customer_id = c.customer_id
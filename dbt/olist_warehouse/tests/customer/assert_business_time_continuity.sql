-- for every non-final business slice, business_valid to 
-- must be equal to the business_valid_from of the next slice
with timelines as (
    select 
        *,
        lead(business_valid_to) over (
                partition by customer_id, knowledge_seq
                order by business_valid_from
        )as next_business_valid_from
    from {{ ref('dim_customer_address_history') }}
)

select *
from timelines
where next_business_valid_from is not null
    and business_valid_to is distinct from next_business_valid_from
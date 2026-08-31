with assertions as (
    select 
        *,
        row_number() over (
            partition by customer_id
            order by system_valid_from
        ) as assertion_seq
    from {{ ref('int_customer_address_assertions') }}
),

knowledge_states as (
    select
        customer_key,
        customer_id,
        assertion_seq as knowledge_seq,
        system_valid_from as knowledge_system_from,
        system_valid_to as knowledge_system_to

    from assertions
),

known_assertions as (
    select 
        k.customer_key,
        k.customer_id,
        k.knowledge_seq,
        k.knowledge_system_from,
        k.knowledge_system_to,

        a.assertion_seq,
        a.city,
        a.state,
        a.zip_code_prefix,
        a.address_effective_at

    from knowledge_states k
    left join assertions a
    on k.customer_key = a.customer_key
        and a.assertion_seq <= k.knowledge_seq
),


with_earliest_following_effective_at as (
    select
        *,
        min(address_effective_at) over (
            partition by customer_id, knowledge_seq
            order by assertion_seq
            rows between 1 following and unbounded following
        ) as earliest_following_effective_at
    from known_assertions
),

surviving_assertions as (
    select *
    from with_earliest_following_effective_at
    where earliest_following_effective_at is null
        or address_effective_at < earliest_following_effective_at
),

with_business_interval as (
    select
        customer_key,
        customer_id,

        knowledge_seq,
        knowledge_system_from,
        knowledge_system_to,

        city,
        state,
        zip_code_prefix,
        
        address_effective_at as business_valid_from,
        lead(address_effective_at) over (
            partition by customer_id, knowledge_seq
            order by address_effective_at
        ) as business_valid_to

    from surviving_assertions
)
select
    customer_key,
    customer_id,

    knowledge_seq,
    knowledge_system_from,
    knowledge_system_to,

    city,
    state,
    zip_code_prefix,
    
    business_valid_from,
    business_valid_to
from with_business_interval
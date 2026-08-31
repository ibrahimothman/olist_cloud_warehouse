-- ensure the knowledge states are moving forward
--  k1.knowledge_system_to equals k2.knowledge_system_from

with knowledge_states as (
    select distinct
        customer_id,
        knowledge_seq,
        knowledge_system_from,
        knowledge_system_to
    from {{ ref('dim_customer_address_history') }}
),

timelines as (
    select
        *,
        lead(knowledge_system_from) over (
            partition by customer_id
            order by knowledge_seq
        ) as next_knowledge_system_from
    from knowledge_states
)

select *
from timelines
where next_knowledge_system_from is not null
    and knowledge_system_to is distinct from next_knowledge_system_from
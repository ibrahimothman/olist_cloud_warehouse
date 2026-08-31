select distinct
    customer_id,
    knowledge_seq,
    knowledge_system_from,
    knowledge_system_to
from {{ ref('dim_customer_address_history') }}
where knowledge_system_to is not null
    and knowledge_system_to <= knowledge_system_from
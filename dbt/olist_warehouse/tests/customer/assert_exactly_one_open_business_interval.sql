select
    customer_id,
    knowledge_seq,
    countif(business_valid_to is null) as open_intervals
from {{ ref('dim_customer_address_history') }}
group by customer_id, knowledge_seq
having countif(business_valid_to is null) != 1
select 
    customer_key,
    customer_id,

    {{ dbt_utils.generate_surrogate_key([
        'customer_key',
        'business_valid_from',
        'knowledge_system_from'
    ]) }} as customer_address_key,

    knowledge_seq,
    knowledge_system_from,
    knowledge_system_to,

    city,
    state,
    zip_code_prefix,
    
    business_valid_from,
    business_valid_to

from {{ ref('int_customer_address_knowledge_states') }}
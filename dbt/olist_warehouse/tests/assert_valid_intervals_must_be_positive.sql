select 
    customer_key,
    system_valid_from,
    system_valid_to,
    system_valid_to - system_valid_from as valid_interval
from {{ ref('dim_customer') }}
where system_valid_to is not null
    and valid_interval <= 0
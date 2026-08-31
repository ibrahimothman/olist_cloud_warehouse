-- Every closed business interval must satisfy
-- business_valid_to > business_valid_from
select 
    *
from {{ ref('dim_customer_address_history') }}
where business_valid_to is not null
    and business_valid_to <= business_valid_from
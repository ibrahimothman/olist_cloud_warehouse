select customer_id
from {{ ref('stg_customers') }}

except distinct

select customer_id
from {{ ref('dim_customer_current') }}

union all

select customer_id
from {{ ref('dim_customer_current') }}

except distinct

select customer_id
from {{ ref('stg_customers') }}
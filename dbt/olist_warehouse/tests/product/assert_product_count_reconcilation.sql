(select product_id
from {{ ref('stg_products') }}

except distinct

select product_id
from {{ ref('dim_product_current') }}
)
union all (

select product_id
from {{ ref('dim_product_current') }}

except distinct

select product_id
from {{ ref('stg_products') }}
)
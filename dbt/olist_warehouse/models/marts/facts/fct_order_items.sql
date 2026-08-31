with order_items as (
    select 
        order_item_id,
        order_id,

        product_id,
        seller_id,

        shipping_limit_date,

        price,
        freight_value

    from {{ ref('stg_order_items') }}
),

orders as (
    select 
        order_id,
        customer_id,
        order_purchase_timestamp
    from {{ ref('stg_orders') }}
),

products as (
    select 
        product_key,
        product_id,
        system_valid_from,
        system_valid_to,
        (row_number() over (
            partition by product_id 
            order by system_valid_from
        ) = 1) as is_first_Veriosn
    from {{ ref('dim_product') }}
    
)

select 
    f.order_item_id,
    f.order_id,

    o.customer_id,
    f.product_id,
    f.seller_id,

    c.customer_key,
    p.product_key,
    d.date_key as purchase_date_key,
    s.seller_key,

    o.order_purchase_timestamp,
    f.shipping_limit_date,

    f.price,
    f.freight_value
    
from order_items f
    
left join orders o
    on f.order_id = o.order_id

left join {{ ref('dim_date') }} d
    on date(o.order_purchase_timestamp) = d.full_date

left join {{ ref('dim_seller') }} s
    on f.seller_id = s.seller_id

left join products p
    on f.product_id = p.product_id
    and 
    (
        
        (
            o.order_purchase_timestamp >= p.system_valid_from
            and (
                o.order_purchase_timestamp < p.system_valid_to
                or p.system_valid_to is null
            )
        )

        or (
            p.is_first_Veriosn
            and o.order_purchase_timestamp < p.system_valid_from
        )

    )

left join {{ ref('dim_customer') }} c
    on o.customer_id = c.customer_id

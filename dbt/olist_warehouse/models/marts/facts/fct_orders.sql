select
    order_id,
    customer_id,
    order_status,

    order_purchase_timestamp,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date,

    purchase_date.date_key as purchase_date_key,
    approved_date.date_key as approved_date_key,
    delivered_carrier_date.date_key as delivered_carrier_date_key,
    delivered_customer_date.date_key as delivered_customer_date_key,
    estimated_delivery_date.date_key as estimated_delivery_date_key,

from {{ ref('stg_orders') }} f

left join {{ ref('dim_date') }} purchase_date
    on date(f.order_purchase_timestamp) = purchase_date.full_date

left join {{ ref('dim_date') }} approved_date
    on date(f.order_approved_at) = approved_date.full_date

left join {{ ref('dim_date') }} delivered_carrier_date
    on date(f.order_delivered_carrier_date) = delivered_carrier_date.full_date

left join {{ ref('dim_date') }} delivered_customer_date
    on date(f.order_delivered_customer_date) = delivered_customer_date.full_date

left join {{ ref('dim_date') }} estimated_delivery_date
    on date(f.order_estimated_delivery_date) = estimated_delivery_date.full_date
with non_processed_ingestion_runs as (
    select load_id
    from {{ source('landing', 'ingestion_runs') }}
    where status = 'ready'
),

changed_orders as (
    select 
        _ingestion_load_id,
        order_id,
        'ORDERS' as change_source
    from {{ ref('stg_orders') }}
    where _ingestion_load_id in (select load_id from non_processed_ingestion_runs)
),

changed_order_items as (
    select 
        _ingestion_load_id,
        order_id,
        'ORDER_ITEMS' as change_source
    from {{ ref('stg_order_items') }}
    where _ingestion_load_id in (select load_id from non_processed_ingestion_runs)
),

affected_orders as (
    select *
    from changed_orders
    union distinct
    select *
    from changed_order_items
)

select

    a._ingestion_load_id,
    a.order_id,
    a.change_source,

    o.order_purchase_timestamp,
    date(o.order_purchase_timestamp) as affected_partition_date,

    case
        when o.order_id is null then 'PENDING_PARENT'
        else 'RESOLVED'
    end as resolution_status

from affected_orders a
left join {{ ref('stg_orders') }} o
    on a.order_id = o.order_id
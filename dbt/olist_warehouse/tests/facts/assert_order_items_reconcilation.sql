with source_keys as (
    select 
        order_item_id,
        order_id
    from {{ ref('stg_order_items') }}
),

fact_keys as (
    select 
        order_item_id,
        order_id
    from {{ ref('fct_order_items') }}
),

missing_keys as (
    select * from source_keys
    except distinct
    select * from fact_keys
),

extra_keys as (
    select * from fact_keys
    except distinct
    select * from source_keys
)

select * from missing_keys
union all
select * from extra_keys
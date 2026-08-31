(
    select seller_id
    from {{ ref('stg_sellers') }}

    except distinct

    select seller_id
    from {{ ref('dim_seller') }}
)
union all
(

    select seller_id
    from {{ ref('dim_seller') }}

    except distinct

    select seller_id
    from {{ ref('stg_sellers') }}
    )
import dagster as dg
from google.cloud import bigquery

from .partitions import order_date_partitions


@dg.asset(
    partitions_def=order_date_partitions,
    deps=[
        dg.AssetKey("fct_order_items"),
    ],
    group_name="analytics",
)
def daily_order_metrics(
    context: dg.AssetExecutionContext,
):
    partition_date = context.partition_key

    client = bigquery.Client()

    query = """
        select
            date(@partition_date) as metric_date,
            count(distinct order_id) as order_count,
            count(*) as item_count,
            sum(price) as revenue,
            sum(freight_value) as freight
        from `olist-506411.dbt_dev.fct_order_items`
        where date(order_purchase_timestamp) = date(@partition_date)
    """

    result = list(
        client.query(
            query,
            job_config=bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter(
                        "partition_date",
                        "DATE",
                        partition_date,
                    )
                ]
            ),
        ).result()
    )

    row = result[0]

    context.add_output_metadata(
        {
            "partition_date": partition_date,
            "order_count": row.order_count,
            "item_count": row.item_count,
            "revenue": float(row.revenue or 0),
            "freight": float(row.freight or 0),
        }
    )
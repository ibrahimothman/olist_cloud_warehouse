import dagster as dg
from google.cloud import bigquery

from .daily_orders_metrics import daily_order_metrics
from .partitions import order_date_partitions


daily_metrics_job = dg.define_asset_job(
    name="daily_metrics_job",
    selection=[daily_order_metrics],
    partitions_def=order_date_partitions,
)


def get_available_order_dates() -> list[str]:
    client = bigquery.Client()

    rows = client.query(
        """
        select distinct
            date(order_purchase_timestamp) as order_date
        from `olist-506411.dbt_dev.fct_order_items`
        where date(order_purchase_timestamp) >= date '2018-11-17'
        order by order_date
        """
    ).result()

    return [
        row.order_date.isoformat()
        for row in rows
    ]


@dg.sensor(
    job=daily_metrics_job,
    minimum_interval_seconds=60,
)
def order_date_partition_sensor(
    context: dg.SensorEvaluationContext,
):
    available_dates = set(get_available_order_dates())

    existing_dates = set(
        context.instance.get_dynamic_partitions(
            "order_dates"
        )
    )

    new_dates = sorted(
        available_dates - existing_dates
    )

    if not new_dates:
        return dg.SkipReason(
            "No new order-date partitions found."
        )

    return dg.SensorResult(
        dynamic_partitions_requests=[
            order_date_partitions.build_add_request(
                new_dates
            )
        ]
    )


@dg.definitions
def defs():
    return dg.Definitions(
        sensors=[order_date_partition_sensor],
        jobs=[daily_metrics_job],
    )
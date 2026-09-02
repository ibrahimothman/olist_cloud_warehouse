import dagster as dg
from google.cloud import bigquery

from .daily_orders_metrics import daily_order_metrics
from .partitions import order_date_partitions


daily_metrics_job = dg.define_asset_job(
    name="daily_metrics_job",
    selection=[daily_order_metrics],
    partitions_def=order_date_partitions,
    executor_def=dg.in_process_executor,
)

def get_ready_impact(client) -> tuple[list[str], list[str]]:
    rows = list(
        client.query(
            """
            select distinct
                _ingestion_load_id as load_id,
                affected_partition_date
            from `olist-506411.dbt_dev.audit_order_partition_impact`
            where resolution_status = 'RESOLVED'
              and affected_partition_date is not null
            """
        ).result()
    )
    dates = sorted({row.affected_partition_date.isoformat() for row in rows})
    load_ids = sorted({row.load_id for row in rows})
    return dates, load_ids


@dg.sensor(
    job=daily_metrics_job,
    minimum_interval_seconds=60,
)
def order_date_partition_sensor(
    context: dg.SensorEvaluationContext,
):
    client = bigquery.Client()
    dates, load_ids = get_ready_impact(client)

    if not dates:
        return dg.SkipReason(
            "No ready audit dates"
        )

    existing_dates = set(
        context.instance.get_dynamic_partitions(
            "order_dates"
        )
    )

    new_dates = [d for d in dates if d not in existing_dates]

    if not new_dates:
        context.log.info("No new order-date partitions found.")

    run_requests = [
        dg.RunRequest(
            run_key=f"daily-metrics-{date}-{'-'.join(load_ids)}",
            partition_key=date,
        )
        for date in dates
    ]    

    client.query(
        """
        update `olist-506411.landing.ingestion_runs`
        set status = 'in_flight'
        where load_id in unnest(@load_ids)
            and status = 'ready'
        """,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter("load_ids", "STRING", load_ids),
            ]
        ),
    ).result()


    return dg.SensorResult(
        run_requests=run_requests,
        dynamic_partitions_requests=(
            [order_date_partitions.build_add_request(new_dates)]
            if new_dates
            else None
        ),
    )


@dg.definitions
def defs():
    return dg.Definitions(
        sensors=[order_date_partition_sensor],
        jobs=[daily_metrics_job],
    )
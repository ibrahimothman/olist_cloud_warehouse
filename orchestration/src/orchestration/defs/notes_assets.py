import dagster as dg
from google.cloud import bigquery

@dg.asset(
    deps=[
        dg.AssetKey("dlt_sql_database_orders"),
        dg.AssetKey("dlt_sql_database_order_items"),
        dg.AssetKey("dlt_sql_database_customers"),
        dg.AssetKey("dlt_sql_database_products"),
        dg.AssetKey("dlt_sql_database_sellers"),
    ],
    group_name="ingestion",
)
def ingestion_runs(context: dg.AssetExecutionContext):
    event = context.instance.get_latest_materialization_event(
        dg.AssetKey("dlt_sql_database_orders")
    )

    if event is None:
        raise dg.Failure("No dlt orders materialization found")

    if event.run_id != context.run_id:
        raise dg.Failure(
            "ingestion_runs must run in the same run as dlt; "
            f"orders last ran in {event.run_id}"
        )

    materialization = event.asset_materialization
    if "dlt_loads_ids" not in materialization.metadata:
        raise dg.Failure("orders materialization has no dlt_loads_ids metadata")

    load_ids = materialization.metadata["dlt_loads_ids"].value
    if not load_ids:
        raise dg.Failure("dlt_loads_ids is empty")

    load_id = load_ids[0]
    context.add_output_metadata(
        metadata={
            "dlt_load_id": load_id,
        }
    )
    client = bigquery.Client()
    job = client.query(
        """
        insert into `olist-506411.landing.ingestion_runs`
        (load_id, dagster_run_id, status, created_at)
        select
        @load_id,
        @dagster_run_id,
        'ready',
        current_timestamp()
        from unnest([1])
        where not exists (
        select 1
        from `olist-506411.landing.ingestion_runs`
        where load_id = @load_id
        )
        """,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("load_id", "STRING", load_id),
                bigquery.ScalarQueryParameter(
                    "dagster_run_id", "STRING", context.run_id
                ),
            ]
        ),
    )
    job.result()
    if job.num_dml_affected_rows:
        context.log.info(f"Wrote ingestion_runs note for load_id={load_id}")
    else:
        context.log.info(f"Note already existed for load_id={load_id}")

@dg.definitions
def defs():
    return dg.Definitions(
        assets=[ingestion_runs],
    )
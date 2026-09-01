import dagster as dg
from dagster_dlt import DagsterDltResource, dlt_assets

from ingestion.ingest import (
    build_source,
    olist_pipeline,
)


@dlt_assets(
    dlt_source=build_source(),
    dlt_pipeline=olist_pipeline,
    name="olist_ingestion",
    group_name="ingestion",
)
def olist_dlt_assets(
    context: dg.AssetExecutionContext,
    dlt: DagsterDltResource,
):
    yield from dlt.run(context=context)


@dg.definitions
def defs():
    return dg.Definitions(
        assets=[olist_dlt_assets],
        resources={
            "dlt": DagsterDltResource(),
        },
    )
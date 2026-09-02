import dagster as dg
from dagster_dlt import DagsterDltResource, dlt_assets
from google.cloud import bigquery

from ingestion.ingest import (
    build_source,
    olist_pipeline,
)

class ExtendedDltResource(DagsterDltResource):
    def extract_resource_metadata(
        self, 
        context, 
        resource,
        load_info,
        dlt_pipeline
    ):
        metadata = dict(super().extract_resource_metadata(
            context, resource, load_info, dlt_pipeline
        ))
        
        load_ids = list(getattr(load_info, "loads_ids", []) or [])
        metadata["dlt_loads_ids"] = dg.MetadataValue.json(load_ids)
        context.log.info(f"dlt loads_ids={load_ids}")     
        return metadata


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
            "dlt": ExtendedDltResource(),
        },
    )
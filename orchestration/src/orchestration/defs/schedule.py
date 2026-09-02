import dagster as dg

from .dlt_assets import olist_dlt_assets
from .dbt_assets import olist_dbt_assets


normal_pipeline_job = dg.define_asset_job(
    name="normal_pipeline_job",
    selection=dg.AssetSelection.assets(
        olist_dlt_assets,
        olist_dbt_assets,
    ),
)


@dg.schedule(
    job=normal_pipeline_job,
    cron_schedule="0 8 * * *",
)
def daily_pipeline_schedule():
    return {}    
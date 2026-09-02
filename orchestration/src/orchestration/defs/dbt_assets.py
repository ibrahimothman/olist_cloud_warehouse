from multiprocessing import current_process
from pathlib import Path

import dagster as dg
from dagster_dbt import (
    DagsterDbtTranslator,
    DbtCliResource,
    DbtProject,
    dbt_assets,
)

class DbtGroupTranslator(DagsterDbtTranslator):
    def get_group_name(self, dbt_resource_props):
        return "dbt"

DBT_PROJECT_DIR = Path(__file__).resolve().parents[4] / "dbt/olist_warehouse"


dbt_project = DbtProject(
    project_dir=DBT_PROJECT_DIR,
)

# Multiprocess step workers reconstruct the whole defs tree. prepare_if_dev()
# would re-run `dbt deps` and block on package-lock.concurrent-update-lock.
if current_process().name == "MainProcess":
    dbt_project.prepare_if_dev()


@dbt_assets(
    manifest=dbt_project.manifest_path,
    dagster_dbt_translator=DbtGroupTranslator(),
)
def olist_dbt_assets(
    context: dg.AssetExecutionContext,
    dbt: DbtCliResource,
):
    yield from dbt.cli(["build"], context=context).stream()

@dg.definitions
def defs():
    return dg.Definitions(
        assets=[olist_dbt_assets],
        resources={
            "dbt": DbtCliResource(
                project_dir=dbt_project,
            ),
        },
    )
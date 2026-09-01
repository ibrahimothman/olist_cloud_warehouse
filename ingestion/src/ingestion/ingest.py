import dlt
import pendulum

from dlt.sources.sql_database import sql_database


TABLE_KEYS = {
    "customers": "customer_id",
    "orders": "order_id",
    "order_items": ["order_id", "order_item_id"],
    "products": "product_id",
    "sellers": "seller_id",
}


def build_source():
    source = sql_database(
        schema="ops_olist",
        table_names=list(TABLE_KEYS.keys()),
    )

    for table_name, primary_key in TABLE_KEYS.items():
        source.resources[table_name].apply_hints(
            write_disposition="merge",
            primary_key=primary_key,
            incremental=dlt.sources.incremental(
                "updated_at",
                initial_value=pendulum.datetime(
                    1970, 1, 1, tz="UTC"
                ),
                range_start="open",
            ),
        )

    return source

olist_pipeline = dlt.pipeline(
    pipeline_name="olist_ingestion",
    destination="bigquery",
    staging="filesystem",
    dataset_name="landing",
)

def run_pipeline():
    return olist_pipeline.run(build_source())

if __name__ == "__main__":
    run_pipeline()
import dagster as dg


order_date_partitions = dg.DynamicPartitionsDefinition(
    name="order_dates"
)
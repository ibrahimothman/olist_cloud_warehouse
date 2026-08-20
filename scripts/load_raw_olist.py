from __future__ import annotations

import csv
import subprocess
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DDL_FILE = PROJECT_ROOT / "sql" / "001_create_raw_tables.sql"


@dataclass(frozen=True)
class TableSpec:
    table: str
    filename: str
    columns: tuple[str, ...]


TABLES = (
    TableSpec(
        "customers",
        "olist_customers_dataset.csv",
        (
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
    ),
    TableSpec(
        "geolocation",
        "olist_geolocation_dataset.csv",
        (
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ),
    ),
    TableSpec(
        "orders",
        "olist_orders_dataset.csv",
        (
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
    ),
    TableSpec(
        "order_items",
        "olist_order_items_dataset.csv",
        (
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
    ),
    TableSpec(
        "order_payments",
        "olist_order_payments_dataset.csv",
        (
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
    ),
    TableSpec(
        "order_reviews",
        "olist_order_reviews_dataset.csv",
        (
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ),
    ),
    TableSpec(
        "products",
        "olist_products_dataset.csv",
        (
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
    ),
    TableSpec(
        "sellers",
        "olist_sellers_dataset.csv",
        (
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ),
    ),
    TableSpec(
        "product_category_name_translation",
        "product_category_name_translation.csv",
        ("product_category_name", "product_category_name_english"),
    ),
)


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        return values

    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def inspect_csv(spec: TableSpec) -> int:
    path = DATA_DIR / spec.filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing source file: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        header = tuple(next(reader))
        if header != spec.columns:
            raise ValueError(
                f"Unexpected columns in {spec.filename}:\n"
                f"expected {spec.columns}\n"
                f"received {header}"
            )
        return sum(1 for _ in reader)


def build_load_sql() -> str:
    statements = ["BEGIN;", DDL_FILE.read_text(encoding="utf-8")]
    for spec in TABLES:
        columns = ", ".join(spec.columns)
        statements.extend(
            (
                f"COPY raw_olist.{spec.table} ({columns})",
                f"FROM '/data/{spec.filename}'",
                "WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8');",
                (
                    "SELECT 'ROW_COUNT|"
                    f"{spec.table}|' || count(*) FROM raw_olist.{spec.table};"
                ),
            )
        )
    statements.append("COMMIT;")
    return "\n".join(statements)


def load_postgres(sql: str) -> dict[str, int]:
    env = read_env()
    user = env.get("POSTGRES_USER", "postgres")
    database = env.get("POSTGRES_DB", "olist")
    command = [
        "docker",
        "compose",
        "exec",
        "-T",
        "database",
        "psql",
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        user,
        "-d",
        database,
    ]
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())

    counts: dict[str, int] = {}
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if line.startswith("ROW_COUNT|"):
            _, table, count = line.split("|", 2)
            counts[table] = int(count)
    return counts


def main() -> None:
    print("Inspecting source CSV files...")
    csv_counts = {spec.table: inspect_csv(spec) for spec in TABLES}

    print("Rebuilding and loading raw_olist in one transaction...")
    database_counts = load_postgres(build_load_sql())

    mismatches: list[str] = []
    for spec in TABLES:
        csv_count = csv_counts[spec.table]
        database_count = database_counts.get(spec.table)
        status = "OK" if database_count == csv_count else "MISMATCH"
        displayed_database_count = database_count if database_count is not None else 0
        print(
            f"{status:8} {spec.table:36} "
            f"CSV={csv_count:>9,} PostgreSQL={displayed_database_count:>9,}"
        )
        if database_count != csv_count:
            mismatches.append(spec.table)

    if mismatches:
        raise RuntimeError(f"Row-count validation failed: {', '.join(mismatches)}")

    print("Raw Olist load completed successfully.")


if __name__ == "__main__":
    main()

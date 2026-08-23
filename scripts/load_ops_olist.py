from __future__ import annotations

import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASELINE_LOADED_AT = "2018-10-17 23:59:59+00"

SEED_FILES = (
    PROJECT_ROOT / "sql" / "002_create_ops_schema.sql",
    PROJECT_ROOT / "sql" / "003_create_ops_catalog.sql",
    PROJECT_ROOT / "sql" / "004_create_ops_customers.sql",
    PROJECT_ROOT / "sql" / "005_create_ops_orders.sql",
    PROJECT_ROOT / "sql" / "006_create_ops_order_items.sql",
    PROJECT_ROOT / "sql" / "008_create_simulator_control.sql",
    PROJECT_ROOT / "sql" / "010_create_anomaly_events.sql",
    PROJECT_ROOT / "sql" / "011_create_reserved_repeats.sql",
    PROJECT_ROOT / "sql" / "012_create_address_sequences.sql",
    PROJECT_ROOT / "sql" / "013_create_product_sequences.sql",
)

EXPECTED_COUNTS = {
    "customers": 96_096,
    "orders": 99_441,
    "order_items": 112_650,
    "products": 32_951,
    "sellers": 3_095,
}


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


def build_seed_sql() -> str:
    parts = [
        "BEGIN;",
        "DROP SCHEMA IF EXISTS ops_olist CASCADE;",
    ]
    for path in SEED_FILES:
        parts.append(f"-- {path.name}")
        parts.append(path.read_text(encoding="utf-8"))
    for table in EXPECTED_COUNTS:
        parts.append(
            "SELECT 'ROW_COUNT|"
            f"{table}|' || count(*) FROM ops_olist.{table};"
        )
    parts.append("COMMIT;")
    return "\n".join(parts)


def run_psql(sql: str) -> str:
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
        "-v",
        f"baseline_loaded_at='{BASELINE_LOADED_AT}'",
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
    return result.stdout


def parse_counts(stdout: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if line.startswith("ROW_COUNT|"):
            _, table, count = line.split("|", 2)
            counts[table] = int(count)
    return counts


def main() -> None:
    print(f"Seeding ops_olist (baseline_loaded_at={BASELINE_LOADED_AT})...")
    stdout = run_psql(build_seed_sql())
    database_counts = parse_counts(stdout)

    mismatches: list[str] = []
    for table, expected in EXPECTED_COUNTS.items():
        actual = database_counts.get(table)
        status = "OK" if actual == expected else "MISMATCH"
        displayed = actual if actual is not None else 0
        print(
            f"{status:8} {table:16} "
            f"expected={expected:>9,} PostgreSQL={displayed:>9,}"
        )
        if actual != expected:
            mismatches.append(table)

    if mismatches:
        raise RuntimeError(
            f"Ops seed row-count validation failed: {', '.join(mismatches)}"
        )

    print("Ops Olist seed completed successfully.")
    print("Run sql/007_reconcile_ops_baseline.sql for full mapping checks.")


if __name__ == "__main__":
    main()

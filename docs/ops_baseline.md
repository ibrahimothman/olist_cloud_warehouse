# Olist Operational Baseline

Status: Frozen Day 0 mapping  
Baseline date: 2026-08-21  
Updated: 2026-08-23  
Generator: `1.0.0`

## Purpose

This document records the raw-to-operational mapping that builds the mutable
`ops_olist` schema from `raw_olist`. The baseline reshapes customer identity
and adds operational metadata. It does not clean, standardize, or exclude
source records.

`raw_olist` remains evidence and is never mutated by this load.

This baseline is Day 0 of warehouse replay. After freeze, the database is
already in this state. Re-running the seed script destroys any simulated
days. See `docs/replay-runbook.md` and `docs/freeze-record.md`.

Related documents:

- `docs/raw-data-audit.md`
- `docs/source-mutation-spec.md`
- `docs/replay-runbook.md`
- `docs/freeze-record.md`

## How to seed

Postgres must already contain `raw_olist`. Then:

```powershell
python scripts/load_ops_olist.py
```

The script drops `ops_olist` with `CASCADE`, recreates it, rebuilds empty
`simulator_control` tables, runs the mapping SQL in one transaction, and
checks expected row counts.

Full mapping checks:

```powershell
Get-Content -Raw .\sql\007_reconcile_ops_baseline.sql | docker compose exec -T database psql -U postgres -d olist -v ON_ERROR_STOP=1 -v baseline_loaded_at="'2018-10-17 23:59:59+00'"
```

## Baseline timestamp

Every imported row uses one technical load time:

```text
baseline_loaded_at = 2018-10-17 23:59:59+00
```

For imported rows:

- `created_at = baseline_loaded_at`
- `updated_at = baseline_loaded_at`

These fields record when the row entered the mutable source, not when Olist
originally created it. Business timestamps (purchase, approval, delivery,
shipping limit) keep their raw values.

The last raw purchase date is `2018-10-17`. Baseline technical time is the
end of that day. Simulation begins the next calendar day, `2018-10-18`.
The baseline does not invent historical `updated_at` values.

## Expected counts

| Table         |    Rows | Mapping                          |
| ------------- | ------: | -------------------------------- |
| `customers`   |  96,096 | One row per `customer_unique_id` |
| `orders`      |  99,441 | One-for-one from raw orders      |
| `order_items` | 112,650 | One-for-one from raw items       |
| `products`    |  32,951 | One-for-one from raw products    |
| `sellers`     |   3,095 | One-for-one from raw sellers     |

## Shared operational columns

Customers, orders, order items, products, and sellers all have:

| Column       | Baseline value       |
| ------------ | -------------------- |
| `is_deleted` | `false`              |
| `deleted_at` | `NULL`               |
| `created_at` | `baseline_loaded_at` |
| `updated_at` | `baseline_loaded_at` |

Soft-delete is inactive until the simulator mutates the source.

## Mapping by file

### `sql/002_create_ops_schema.sql`

Creates schema `ops_olist` in database `olist`, beside `raw_olist`. No tables.

### `sql/003_create_ops_catalog.sql`

Copies **products** and **sellers** one-for-one.

Products:

- Preserve `product_id` as the primary key.
- Preserve null categories and measurements, including 610 missing categories
  and 4 zero weights.
- Rename only operational column names: `product_name_lenght` →
  `product_name_length`, `product_description_lenght` →
  `product_description_length`.
- Do not look up English category translations.

Sellers:

- Preserve `seller_id` as the primary key.
- Preserve ZIP, city, and state, including noncanonical city strings.
- Do not look up geolocation.

### `sql/004_create_ops_customers.sql`

This is the only identity reshape.

Raw `customers` is one order-scoped snapshot per `customer_id` (99,441 rows).
Operational `customers` is one persistent person per `customer_unique_id`
(96,096 rows).

Rules:

- `customer_id` in ops = raw `customer_unique_id`.
- Address comes from the latest associated order.
- Equal `order_purchase_timestamp` values break ties with `order_id DESC`.
- `address_effective_at` is that latest purchase timestamp.
- Email is deterministic: `customer_<unique_id>@olist.example`.
- Email is not unique by constraint.

Example: person `0178b244a5c281fb2ade54038dd4b161` is stored as Novo Horizonte
(2018-07-28), not Guaratinguetá (2017-05-10). Address chronology cannot come
from raw customers alone; the order timestamp supplies it.

### `sql/005_create_ops_orders.sql`

Copies every raw order. No status or timestamp filter.

- Preserve `order_id`.
- Replace the order-scoped raw `customer_id` with `customer_unique_id`.
- Copy ZIP, city, and state from the **raw** customer snapshot for that order
  onto the order as `shipping_*`. Do not use `ops_olist.customers`, which holds
  only the latest profile address.
- Preserve `order_status` and all business timestamps.

Traceability stays `order_id` → raw order → raw `customer_id` → original
address snapshot. No extra lineage column.

Example: order `a72698cb5818851e1f19815692cf256b` keeps shipping city
`guaratingueta` even though the operational customer profile is Novo Horizonte.

Foreign key: `orders.customer_id` references `ops_olist.customers`.

### `sql/006_create_ops_order_items.sql`

Copies every raw item. No quantity aggregation and no monetary recalculation.

- Preserve composite key `(order_id, order_item_id)`.
- Preserve product and seller references, price, freight, and shipping limit.
- Retain the four invalid 2020 shipping-limit dates.

Foreign keys reference `ops_olist.orders`, `products`, and `sellers`.

### `sql/007_reconcile_ops_baseline.sql`

Read-only checks. Mapping violations should return 0. Known imperfections
should still be visible:

- 610 products with missing category
- 4 products with zero weight
- 4 items with 2020 shipping limits
- 775 orders with no items
- noncanonical seller cities

## Deferred data

Not loaded into `ops_olist`:

- Payments
- Reviews
- Geolocation rows
- Category-translation rows

Those tables remain in `raw_olist` as optional references.

## What this baseline does not do

- Trim, case-fold, or correct cities, ZIPs, or categories
- Drop canceled, unavailable, or late-August/October orders
- Fix impossible timestamp sequences
- Treat price as a product attribute
- Collapse repeated item rows into a quantity column

Known raw imperfections remain observable so later warehouse work can decide
quarantine, acceptance, or correction policy.

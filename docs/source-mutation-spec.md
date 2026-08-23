# Olist Source Mutation Specification

Status: Frozen public contract  
Created: 2026-08-21  
Updated: 2026-08-23  
Generator: `1.0.0`

## Purpose

This document defines the normal behavior of the mutable Olist operational
source. The source exists to exercise cloud-warehouse ingestion, incremental
processing, dimensional history, reconciliation, and data-quality decisions.

The simulator is intentionally small. A behavior belongs in the simulator only
when it forces a selected warehouse decision. Business realism that does not
serve that purpose is out of scope.

This is a public source contract. It does not contain private anomaly counts,
dates, identifiers, schedules, or answer-key details. The frozen operator
`seed_ref` is recorded only on `docs/freeze-record.md`.

Related documents:

- `docs/raw-data-audit.md`
- `docs/ops_baseline.md`
- `docs/anomaly-capability-spec.md`
- `docs/warehouse-capability-matrix.md`
- `docs/replay-runbook.md`
- `docs/freeze-record.md`

## Schema Boundaries

### `raw_olist`

- Immutable copy of the original Olist CSV files.
- Never mutated or cleaned.
- Retained for audit and source traceability.

### `ops_olist`

- Mutable operational source consumed by ingestion.
- Contains customers, products, sellers, orders, and order items.
- Contains normal changes and selected source-level imperfections.
- Must not contain anomaly flags or generator-only metadata.
- May receive one sealed additive nullable column mid-run. Historical rows
  stay null. The warehouse must not assume the Day 0 column list is final.

### `simulator_control`

- Private simulator state that must not be ingested by the warehouse.
- Tracks runs, progress, and generated-order scheduling.
- May contain private configuration references.

Private anomaly and answer-key directories remain outside the warehouse-facing
contract.

## Baseline

The simulator begins from the reconciled `ops_olist` baseline built from
`raw_olist`.

| Table         | Baseline rows |
| ------------- | ------------: |
| `customers`   |        96,096 |
| `orders`      |        99,441 |
| `order_items` |       112,650 |
| `products`    |        32,951 |
| `sellers`     |         3,095 |

Known raw imperfections remain in the operational baseline. Normal simulation
does not repair them unless a selected normal correction explicitly targets a
record.

All imported baseline rows use:

```text
created_at = 2018-10-17 23:59:59+00
updated_at = 2018-10-17 23:59:59+00
```

Business timestamps retain their original Olist values.

## Simulation Calendar and Scale

| Setting                      | Value                             |
| ---------------------------- | --------------------------------- |
| First simulated date         | `2018-10-18`                      |
| Duration                     | 90 days                           |
| Final simulated date         | `2019-01-15`                      |
| Transaction boundary         | One transaction per simulated day |
| Daily new orders             | 40 to 60                          |
| Approximate daily mean       | 50                                |
| Approximate total new orders | 4,500                             |

The simulator does not model weekdays, holidays, marketing campaigns,
seasonality, churn, inventory, or supply-chain behavior. Daily order variation
is bounded deterministic randomness without a business narrative.

## Determinism and Resume Behavior

The simulator must be reproducible and safely resumable.

- A private fixed seed controls deterministic generation.
- Randomness is derived per simulated date rather than from one unbounded
  process-wide random stream.
- Generated identifiers are deterministic.
- The progress marker is updated in the same transaction as the day's source
  changes.
- A failed day rolls back completely.
- Resume begins on the day after the last successfully committed date.
- Rebuilding the baseline and rerunning with the same frozen configuration must
  produce identical operational data and a matching private answer key.

The private control state should record at least:

- Run identifier
- Generator version
- Start and end dates
- Last completed date
- Run status
- Private seed reference

Generated-order tracking remains in `simulator_control`; no `is_generated`
column is added to `ops_olist`.

## Replay

Warehouse work consumes one committed simulated day at a time. The simulator
CLI defaults to a single-day advance and prints the inclusive extract cutoff
for that day. A warehouse failure retries the same cutoff and must not advance
the source.

`--until-done` was freeze-generation behavior. Freeze is complete. The
database is at Day 0. Warehouse work advances one day at a time from there.

The public loop, cutoff rule, landing metadata, and retry contract are in
`docs/replay-runbook.md`. The frozen version and answer-key checksum are in
`docs/freeze-record.md`.

## Customer Creation

Approximately 95% of new orders create a new customer. Approximately 5% use an
existing active customer. This preserves Olist's low repeat-customer behavior
while still producing repeat orders.

A small number of those existing-customer slots may be reserved so a selected
source scenario has a later generated fact. Reserved repeats use the normal
daily order budget and do not increase volume.

A new customer receives:

- A deterministic opaque `customer_id`
- A deterministic synthetic email
- A location tuple sampled from existing customer locations
- `address_effective_at` equal to the business creation time
- `is_deleted = false`
- `deleted_at = NULL`
- Matching technical `created_at` and `updated_at`

The generated location must use ZIP, city, and state as one tuple. The
simulator must not independently combine ZIPs, cities, and states.

Deleted customers are not selected for new orders.

## Normal Customer Mutations

Only customers receive routine daily dimensional mutations in v1. A small
planned set of products also receives a category reclassification so
category-level facts can be join-tested. Sellers stay static.

### Address changes

Target scale across the complete run: approximately 100 to 200 changes.

For each normal address change:

- Select an active customer not already normally mutated that day.
- Select a different existing location tuple.
- Update `zip_code_prefix`, `city`, and `state` atomically.
- Set `address_effective_at` to the business change time.
- Set `updated_at` to the technical change time.
- Do not update historical order shipping addresses.

This behavior exercises customer Type 2 history and historical address
snapshots.

A small number of those changes are reserved for clean sequences: a
generated order that copies the current address, then a later normal move,
then another generated order on the following day. The after-order is never
placed on the change day, so a warehouse daily batch can tell the move and
the later fact apart. Those sequences use the existing daily address-change
and existing-customer order budgets. They do not increase volume, and they
do not absorb every repeat order or every address change.

### Email corrections

Target scale across the complete run: approximately 20 to 40 corrections.

For each normal email correction:

- Select an active customer not already normally mutated that day.
- Replace the email with another valid deterministic value.
- Update `updated_at`.
- Do not change `address_effective_at`.

This behavior exercises a Type 1 correction decision independently of address
history.

### Customer soft deletes

Target scale across the complete run: approximately 10 to 20 deletes.

For each normal soft delete:

- Select an active customer.
- Set `is_deleted = true`.
- Set `deleted_at` and `updated_at` to the deletion time.
- Preserve the customer row and all historical orders.
- Stop selecting the customer for future orders or normal mutations.

Customers are the only entity receiving normal soft deletes in v1. Product and
seller soft-delete columns remain unused by the normal simulator.

## Products and Sellers

Sellers remain static during normal v1 simulation. A small number of products
receive a category reclassification. The eight planned SKUs are a volume mix,
not a random draw: one high-volume product (at least 50 lifetime item rows)
and seven long-tail products (at most five). A Type 1 overwrite on the head
SKU visibly restates category revenue; the long-tail SKUs test that the same
join still works when the totals would not move a report.

For each planned product-category sequence:

- Keep the same `product_id`.
- Change `product_category_name` to a different existing non-null category.
- Set `updated_at` to the technical change time.
- Do not rewrite historical `order_items`. Category is not snapshotted on the
  item.
- Guarantee a generated sale of that product before the change and another
  generated sale on the following day, by preferring an existing basket
  template that already contains the product. Daily order volume does not
  increase. The after-sale is never placed on the change day.

Existing source-quality conditions remain visible. Soft-deleted products or
sellers, if introduced later, must not be selected for future items. No new
products or sellers are created. No product-price, inventory, seller-performance,
or catalog-enrichment model is introduced. Seller location is not mutated.

The missing categories, zero product weights, noncanonical seller cities, and
reference-data gaps already provide warehouse quality cases without additional
seller mutations.

## New Order Generation

For every new order:

1. Select or create an active customer.
2. Generate a deterministic opaque `order_id`.
3. Copy the customer's current ZIP, city, and state into the order shipping
   address fields.
4. Set `order_status = 'created'`.
5. Set `order_purchase_timestamp` to the business purchase time.
6. Set an estimated-delivery timestamp.
7. Leave later lifecycle milestones null.
8. Insert the order and all of its items in the same daily transaction.
9. Set matching technical creation and update timestamps.

Normal orders always begin with a non-null customer. The customer FK uses
`ON DELETE SET NULL`, so a later hard customer deletion may preserve the order
with a null reference.

## Basket Templates

New item composition is based on historical orders with items. A selected
historical basket acts as a template for:

- Item count
- Repeated-product quantities
- Product and seller combinations
- Multi-seller composition
- Item prices
- Freight values

The simulator replaces the order identifier and rebases applicable business
timestamps. `order_item_id` remains sequential from 1 with no gaps.

The template pool is the Day 0 historical set: orders whose technical
`created_at` is the baseline load time and whose purchase timestamp is
before the first simulated date. Later inserts with earlier purchase
times are not templates. Reloading the pool on a later day must return
the same set.

The normal template pool must also exclude records that cannot support a
coherent new order, including the four item rows with shipping limits in
2020.

Template sampling preserves the observed marketplace shape without separately
modeling category demand, seller popularity, quantities, prices, freight, or
multi-seller probabilities.

## Order Items

One row represents one purchased unit.

Normal behavior:

- Repeated units use additional rows rather than a quantity column.
- The primary key is `(order_id, order_item_id)`.
- Product and seller references are valid.
- `price` is the immutable purchase-time price.
- `freight_value` is immutable after purchase.
- Zero freight is allowed.
- `shipping_limit_date` is rebased from a valid historical template offset.
- Items are not normally updated or soft-deleted after insertion.

## Normal Order Lifecycle

Generated orders progress through the current-row state machine:

```text
created
  -> approved
  -> invoiced
  -> processing
  -> shipped
  -> delivered
```

A small normal minority may terminate before delivery as `canceled` or
`unavailable`. Exact rates belong to frozen simulator configuration rather than
this public contract.

Normal lifecycle rules:

- An order advances at most one state per simulated day.
- States never move backward.
- `delivered`, `canceled`, and `unavailable` are terminal.
- Terminal orders never advance again.
- `order_approved_at` is populated at approval.
- `order_delivered_carrier_date` is populated when shipped.
- `order_delivered_customer_date` is populated when delivered.
- `updated_at` changes at every committed transition.
- Milestone timestamps follow the normal lifecycle order.

Intermediate statuses without dedicated business timestamp columns remain
observable through row changes and later CDC events.

Imported baseline orders are never advanced. The simulator privately tracks and
advances only generated orders. This avoids inventing missing history for stale
or inconsistent imported orders.

## Daily Transaction

Each simulated day is processed atomically:

```text
begin transaction
verify run state and expected date
apply planned address sequences and normal customer mutations
apply planned product-category changes
advance eligible generated orders
create new customers, orders, and order items
validate normal writes
apply sealed private scenarios
validate private scenario effects
update simulator progress
commit
```

An error in any step rolls back the entire day, including its progress marker.

## Normal-Path Validation

Before committing a simulated day, normal-path validation must confirm:

- New customer and order identifiers are unique.
- New normal orders have active, non-null customers.
- New items reference valid orders, products, and sellers.
- Item IDs begin at 1 and contain no gaps.
- Order shipping addresses equal the customer's address at purchase time.
- Normal milestone timestamps follow lifecycle order.
- No terminal order was advanced.
- No soft-deleted customer was selected.
- Address changes updated ZIP, city, and state together.
- Daily generated counts match the deterministic plan.

Normal validation must not publish or expose private anomaly classifications.
Private scenarios may bypass selected normal rules through sealed implementation
paths while writing to the same warehouse-facing source tables.

## Deletion Semantics

### Soft deletion

Normal v1 soft deletion is exercised only on customers. The row remains in the
source and `updated_at` changes, making the deletion visible to timestamp-based
incremental ingestion.

### Hard deletion

Hard deletion is deferred until the CDC phase. The customer FK uses
`ON DELETE SET NULL`, preserving historical orders while clearing their customer
reference.

A hard delete may be poorly observed by timestamp-based batch ingestion because
the customer row disappears and the FK action does not automatically update the
application-maintained `updated_at`. Debezium is expected to expose the delete
and resulting child updates later.

### True non-null orphans

The customer FK prevents committed orders from holding a non-null missing
customer identifier. A true non-null orphan scenario therefore belongs in the
ingestion layer, not the constrained operational table.

## Public and Private Boundary

Warehouse developers may know the normal source contract in this document.
During warehouse development they must not inspect:

```text
source_simulator/private/
validation/answer_key/
```

The private implementation may define exact anomaly types, counts, identifiers,
dates, schedules, and expected outcomes. None of those details may appear in
`ops_olist` or in warehouse-facing documentation.

The simulator is frozen at generator `1.0.0`. The reveal-free checksum is in
`docs/freeze-record.md`. The answer key is opened only after ingestion,
models, tests, detected issues, and assumptions have been completed and
documented.

## Explicitly Deferred Features

The following are outside normal v1 simulation:

- Payments and reviews
- New products and sellers
- Product-price changes
- Seller normal mutations
- Inventory and fulfillment systems
- Returns and refunds
- Marketing campaigns and demand seasonality
- Customer churn or behavioral scoring
- Product popularity models
- Order-item corrections and deletions
- Normal hard deletes
- Reactivation after soft deletion

## Acceptance Criteria

The frozen normal source satisfies:

- A baseline can run through all 90 simulated days.
- A run can stop and resume without changing its final result.
- Rebuilding with the same frozen configuration is deterministic.
- Approximately 4,500 coherent new orders are produced.
- New customers, address changes, email corrections, and customer soft deletes
  fall within their configured ranges.
- A small number of product-category changes have generated item sales before
  the change and on the following day.
- Generated order items preserve valid keys and source-like basket structure.
- Generated order states progress forward and terminal states stop.
- Imported baseline orders and their known imperfections remain unchanged.
- No generator-only or anomaly-answer metadata appears in `ops_olist`.
- The warehouse can consume only `ops_olist` without access to private simulator
  state.
- One-day replay is the default CLI mode, and a failed warehouse job can retry
  the same extract cutoff without advancing the source.
- One additive nullable column appears once mid-run and is not backfilled onto
  rows that already existed.

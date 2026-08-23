# Olist Anomaly Capability Specification

Status: Frozen public contract  
Created: 2026-08-22  
Updated: 2026-08-23  
Generator: `1.0.0`

## Purpose

This document defines the deliberate anomaly classes selected for the mutable
Olist source. Each class exists to force a distinct warehouse ingestion,
modeling, reconciliation, or data-quality decision.

This is a public capability contract. It does not disclose exact event counts,
dates, identifiers, schedules, selection rules, or answer-key outcomes.
Those details remain sealed until evaluation.

Related documents:

- `docs/source-mutation-spec.md`
- `docs/warehouse-capability-matrix.md`
- `docs/raw-data-audit.md`
- `docs/replay-runbook.md`
- `docs/freeze-record.md`

## Scope Principle

The anomaly set is intentionally small. A scenario belongs in source v1 only
when it exercises a warehouse decision not already covered by normal source
mutations or by imperfections preserved from the original Olist data.

The simulator must not add random corruption merely to make the source appear
messy. Selected anomalies should remain sparse enough that normal operational
behavior is still the dominant pattern.

## Time Terminology

Three different clocks must not be conflated:

- Business time describes when an order, address, or other business event is
  effective.
- Source technical time describes when the operational row is inserted or
  changed, using `created_at` and `updated_at`.
- Ingestion arrival time describes when a committed source record or event is
  delivered to the warehouse.

A record can be historical by business time while still being newly inserted
in the source. That is different from a record that existed in the source but
was delayed by ingestion.

## Selected Source Anomalies

### Backdated customer address change

An existing active customer receives an address correction during the current
simulated day, but `address_effective_at` indicates that the corrected address
became effective in an earlier business period.

Source behavior:

- Update ZIP, city, and state as one coherent location tuple.
- Preserve the customer identifier.
- Set `updated_at` to the current source processing time.
- Set `address_effective_at` to an earlier business-effective time.
- Preserve historical order shipping-address snapshots.
- Select a customer who already has orders on both sides of the new
  `address_effective_at`. Those bracketing orders must ship to the
  pre-correction profile address, so a mismatch is about the correction
  rather than an older raw snapshot. Reserve one later generated order
  on the next simulated day, the same after-fact rule used by planned
  address and product sequences. Processing days leave enough remaining
  calendar for that later order.

Warehouse decision exercised:

- Distinguish effective time from processing and load time.
- Repair or restate SCD Type 2 validity ranges.
- Decide whether historical fact-to-dimension assignments require correction.

This differs from a normal address change because the effective time is not the
current simulated day.

### Backfilled historical order

A coherent order and its items are inserted into the source during the current
simulated day, while the purchase timestamp belongs to an earlier business
period. The order did not previously exist in the operational source.

Source behavior:

- Insert a new deterministic order identifier.
- Reference a customer that exists in the source at commit time.
- Use coherent order items with valid product and seller references.
- Set source technical timestamps to the current processing day.
- Set the purchase and related business timestamps to a valid earlier period.
- Preserve normal order-item grain and key rules.

Warehouse decision exercised:

- Insert a newly discovered fact into an older business partition.
- Recompute affected historical aggregates or incremental models.
- Distinguish source creation time from business event time.

This is a source backfill, not an ingestion-delayed fact. An ingestion-delayed
fact already existed in the source and is delivered late by the pipeline; that
case is deferred to the ingestion phase.

### Duplicate customer identity

A new customer row uses a distinct source customer identifier but represents
an identity already present in the source. The duplicate is indicated through
a warehouse-observable identity attribute or normalized equivalent; no private
classification is written to `ops_olist`.

Source behavior:

- Preserve primary-key uniqueness and all required fields.
- Use a separate customer identifier.
- Provide an identity collision that can be investigated from source data.
- Allow orders to reference either source identifier normally.

Warehouse decision exercised:

- Select and test an appropriate customer business key.
- Detect duplicate identities.
- Decide whether to merge, cross-reference, or quarantine the records.
- Preserve source-key traceability even if identities are resolved.

The exact identity signal and affected customers belong to the sealed private
configuration.

### Customer correction with stale updated_at

A customer attribute is corrected without advancing `updated_at` as required
by the normal technical metadata contract.

Source behavior:

- Preserve the row and primary key.
- Apply a valid attribute correction.
- Do not publish an anomaly flag or classification.
- Deliberately leave the normal incremental watermark unchanged.

Warehouse decision exercised:

- Recognize that a timestamp watermark alone cannot detect every source change.
- Define periodic source-to-target reconciliation or snapshot comparison.
- Document the recovery policy for changes missed by normal incremental loads.

This scenario is intentionally invisible to a strict `updated_at` incremental
query. Detection requires reconciliation rather than special generator-aware
logic.

### Additive schema change

One nullable column is added to an existing `ops_olist` table during the run.
The change is additive only. The simulator does not change types, rename
columns, or drop columns.

Source behavior:

- Apply the column once, mid-run, after the warehouse has already ingested the
  prior schema.
- Leave enough calendar after the change for later writes.
- Do not backfill rows that already existed when the column appeared.
- Later inserts and updates may populate the new column.
- Do not publish an anomaly flag or classification on the row.

Warehouse decision exercised:

- Evolve ingestion and staging models when the source schema changes.
- Decide whether historical nulls are unknown, inapplicable, or pending backfill.
- Update contracts and tests for an upstream additive change.

The table, column, type, and processing date belong to the sealed private
configuration.

## Scenarios Assigned To Other Layers

The following capabilities are not implemented as source-table anomalies in
this phase:

| Capability                                     | Correct layer                               | Reason                                                                                             |
| ---------------------------------------------- | ------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Customer delivered after its order             | Ingestion                                   | Independent table or event delivery can create an inferred member without violating the source FK. |
| Non-null order reference to a missing customer | Ingestion or an unconstrained source defect | The operational customer FK prevents this committed state.                                         |
| Fact that existed in source but arrives late   | Ingestion                                   | The delay occurs after the source commit.                                                          |
| Duplicate event delivery                       | Ingestion or CDC                            | This is a replay and idempotency concern, not duplicate source state.                              |
| Out-of-order change events                     | Ingestion or CDC                            | Ordering requires event metadata and delivery sequencing.                                          |
| Hard customer deletion                         | CDC                                         | Debezium will later expose the delete and FK side effects.                                         |
| Multiple observable changes on the same day    | CDC                                         | A current-row batch source cannot expose overwritten intermediate states reliably.                 |

## Existing Baseline Issues

The simulator must not recreate anomaly classes already supplied by the Olist
baseline. Existing examples include incomplete delivered snapshots, timestamp
sequence problems, orders without items in inconsistent statuses, missing
product descriptions, noncanonical seller cities, and invalid 2020 shipping
limits.

Those records remain baseline quality findings. The private answer key must
distinguish preserved baseline issues from anomalies deliberately injected by
the simulator.

## Transaction Placement

Each simulated day remains one atomic transaction:

```text
begin transaction
verify run state and expected date
apply planned address sequences and normal customer mutations
apply planned product-category changes
advance eligible generated orders
create new customers, orders, and order items
validate normal writes
apply sealed source anomalies
validate private anomaly effects
update simulator progress
commit
```

Normal validation runs before anomaly injection so intentional exceptions do
not weaken or complicate the public normal-path checks. Private validation then
confirms that scheduled anomalies were applied exactly as intended. A failure
in either path rolls back the entire simulated day.

## Private Implementation Contract

The private anomaly implementation must:

- Be deterministic for the frozen simulator configuration.
- Receive the active database transaction, run identifier, and simulated date.
- Never open or commit an independent database transaction.
- Apply only scenarios scheduled for the current date.
- Keep exact schedules and selection rules outside public modules.
- Avoid adding generator metadata or anomaly flags to `ops_olist`.
- Record enough private evidence to validate the mutation and build the answer
  key.
- Fail the day if an expected target or precondition is unavailable.

Where practical, different anomaly classes should affect different records so
that accidental scenario overlap does not create an unplanned extra class.

## Private Answer Key

The sealed answer key must contain enough information to evaluate discovery and
handling after warehouse development. At minimum it must be able to identify:

- Simulator run and generator version
- An opaque anomaly event identifier
- Anomaly capability class
- Simulated processing date
- Affected source entity and identifier
- Relevant related identifiers
- Before and after evidence or fingerprints
- The warehouse capability the scenario is intended to exercise

The answer key must not be stored in `ops_olist` or ingested by the warehouse.
A reveal-free run report may publish only overall success, simulator version,
and the answer-key checksum. It must not publish per-class counts, dates, or
identifiers.

## Blindness And Freeze Protocol

During warehouse development, do not inspect:

```text
source_simulator/private/
validation/answer_key/
```

Freeze is complete. Generator `1.0.0` and the reveal-free checksum are in
`docs/freeze-record.md`. The database is at Day 0.

Remaining warehouse protocol:

1. Complete ingestion, warehouse models, tests, detected issues, and written
   assumptions using only the public contracts and observed data.
2. Reveal the answer key only for final evaluation.

Knowing the selected capability classes is allowed. Knowing which records,
dates, counts, or exact mechanisms implement them is not. Injection dates
are derived at run time from the private seed and are not written as
literals. Only classes that need a later warehouse-visible fact exclude
the run tail.

## Acceptance Criteria

The frozen anomaly set satisfies:

- All selected source capability classes can occur deterministically.
- Normal operations still pass public validation before anomalies are applied.
- Each scheduled anomaly passes sealed private validation.
- Source primary keys and required structural relationships remain valid.
- No answer-key metadata appears in `ops_olist`.
- Source backfills are clearly separated from ingestion-delayed records.
- Inferred-member, orphan-event, replay, ordering, and hard-delete cases remain
  assigned to their correct later phases.
- A complete rerun from the same baseline produces matching operational data
  and a matching private answer-key checksum.

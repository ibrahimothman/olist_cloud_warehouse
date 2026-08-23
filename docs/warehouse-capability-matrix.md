# Warehouse Capability Matrix

Status: Frozen public contract  
Created: 2026-08-20  
Updated: 2026-08-23  
Generator: `1.0.0`

## Purpose

This document defines the warehouse capabilities that the mutable Olist source
is intended to exercise. It deliberately does not describe exact injected
records, dates, counts, identifiers, or anomaly-generation mechanisms.

The project is an exercise in discovering and handling imperfect source data.
Warehouse development must not be tailored to the generator's private answer
key.

Related documents:

- `docs/source-mutation-spec.md`
- `docs/anomaly-capability-spec.md`
- `docs/ops_baseline.md`
- `docs/replay-runbook.md`
- `docs/freeze-record.md`

## Scope Principle

A source behavior belongs in the project only when it forces a meaningful
ingestion, modeling, reconciliation, or data-quality decision.

The simulator does not need realistic marketing campaigns, churn, inventory,
supply-chain behavior, or other business detail that does not support a chosen
warehouse capability.

## Public Capability Matrix

| Capability                       | Origin layer               | Warehouse decision exercised                                 |
| -------------------------------- | -------------------------- | ------------------------------------------------------------ |
| Customer attribute changes       | Source                     | Type 1 versus Type 2 treatment and history preservation      |
| Product category corrections     | Source                     | Correction semantics and historical category assignment      |
| Source change without watermark  | Source                     | Reconciliation beyond incremental `updated_at`               |
| Order lifecycle updates          | Source                     | Fact updates, accumulating snapshots, and terminal states    |
| Backdated changes                | Source                     | Effective time versus processing and load time               |
| Multiple changes on the same day | Source and CDC             | Change ordering and prevention of lost intermediate versions |
| Late-arriving customer data      | Ingestion                  | Inferred-member creation and later completion                |
| True orphan order reference      | Source defect or ingestion | Unknown-member policy and reconciliation                     |
| Duplicate customer identity      | Source                     | Business-key selection, matching, and deduplication policy   |
| Duplicate change event           | Ingestion                  | Idempotency and replay protection                            |
| Out-of-order change event        | Ingestion                  | Sequence handling and stale-update protection                |
| Backfilled historical fact       | Source                     | Historical partitions, aggregates, and incremental backfills |
| Ingestion-delayed fact           | Ingestion                  | Delivery completeness, replay, and lookback policy           |
| Existing source-quality issue    | Source baseline            | Staging tests, quarantine, acceptance, or correction policy  |
| Additive schema change           | Source                     | Ingestion schema evolution and historical-null policy        |

The matrix describes capability classes, not the exact cases that will occur in
a generated dataset.

## Layer Responsibilities

### Source simulator

- Maintains current operational state.
- Creates new customers, orders, and order items.
- Applies selected normal customer changes and planned product-category
  sequences.
- Advances generated orders through a minimal lifecycle.
- Produces a small number of controlled source-level imperfections.
- Sellers remain static in v1.
- Does not implement warehouse history, inferred members, or dimensional
  transformations.

### Ingestion and CDC

- Captures committed source changes.
- Preserves identifiers and source timestamps.
- May expose delivery delays, duplicates, replays, or ordering differences.
- Supplies metadata required for idempotency and event ordering.

### Warehouse

The warehouse consumes `ops_olist` by replaying committed days. It extracts
through the printed cutoff after each day, then transforms. It does not start
from the finished 90-day database. See `docs/replay-runbook.md`.

- Standardizes and validates landed records.
- Selects business keys and resolves identities.
- Builds dimensional history.
- Handles inferred and unknown members.
- Reconciles late, duplicate, backdated, and out-of-order data.
- Implements incremental models and backfill policies.
- Reports quality outcomes without relying on the private answer key.

## Constraint Principles

Database constraints are selected according to the capability matrix rather
than added automatically.

The source should enforce structural rules needed for reliable normal
operation, such as primary keys, required technical identifiers, and item
numbering. Normal simulator writes should also follow expected relationships
and lifecycle rules.

Rules that would prevent a deliberately selected source defect may be enforced
in normal simulator logic instead of as unconditional database constraints.
Late-arriving dimensions should normally be produced by ingestion timing rather
than by breaking source referential integrity.

## Blindness Boundary

Warehouse developers may use:

- The source schema and column definitions as observed, including later
  additive drift. Day 0 is not the final column list.
- Normal business semantics
- The expected order lifecycle
- Published ingestion metadata and contracts
- Direct profiling of the generated source and landed data

During warehouse development they must not inspect:

```text
source_simulator/private/
validation/answer_key/
```

They must also avoid using:

- Exact injected anomaly counts
- Injection dates or affected identifiers
- Generator branches or random seeds
- Queries copied from generator validation
- Expected test failures derived from the answer key

Generated source records must not contain anomaly flags, test-case labels, or
other fields that reveal the private classification.

## Freeze and Evaluation Protocol

Freeze is complete. The public record is `docs/freeze-record.md`. The
database is at Day 0. Private generator directories remain sealed.

Before opening the answer key, complete and record:

- Ingestion behavior
- Warehouse models
- Dimensional-history decisions
- Incremental and reconciliation logic
- Data-quality tests
- Detected issues and working assumptions

Final evaluation compares the warehouse results with the sealed answer key and
classifies:

- Correctly discovered and handled cases
- Detected but mishandled cases
- Missed cases
- Normal records incorrectly classified as problems
- Modeling assumptions invalidated by the source

The first comparison with the answer key is an evaluation step, not an input to
the initial warehouse design.

## Success Criteria

The source and ingestion design is sufficient when every selected capability
can occur without adding unrelated business simulation. The warehouse succeeds
when it discovers and handles the resulting data based on source behavior and
published contracts rather than prior knowledge of the private cases.

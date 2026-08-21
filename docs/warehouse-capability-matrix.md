# Warehouse Capability Matrix

Status: Public project contract  
Created: 2026-08-20

## Purpose

This document defines the warehouse capabilities that the mutable Olist source
is intended to exercise. It deliberately does not describe exact injected
records, dates, counts, identifiers, or anomaly-generation mechanisms.

The project is an exercise in discovering and handling imperfect source data.
Warehouse development must not be tailored to the generator's private answer
key.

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
| Product or seller corrections    | Source                     | Correction semantics and dimensional history                 |
| Order lifecycle updates          | Source                     | Fact updates, accumulating snapshots, and terminal states    |
| Backdated changes                | Source                     | Effective time versus processing and load time               |
| Multiple changes on the same day | Source and CDC             | Change ordering and prevention of lost intermediate versions |
| Late-arriving customer data      | Ingestion                  | Inferred-member creation and later completion                |
| True orphan order reference      | Source defect or ingestion | Unknown-member policy and reconciliation                     |
| Duplicate customer identity      | Source                     | Business-key selection, matching, and deduplication policy   |
| Duplicate change event           | Ingestion                  | Idempotency and replay protection                            |
| Out-of-order change event        | Ingestion                  | Sequence handling and stale-update protection                |
| Late historical record           | Ingestion                  | Incremental watermarks, lookback windows, and backfills      |
| Existing source-quality issue    | Source baseline            | Staging tests, quarantine, acceptance, or correction policy  |

The matrix describes capability classes, not the exact cases that will occur in
a generated dataset.

## Layer Responsibilities

### Source simulator

- Maintains current operational state.
- Creates new customers, orders, and order items.
- Applies selected normal entity changes.
- Advances orders through a minimal lifecycle.
- Produces a small number of controlled source-level imperfections.
- Does not implement warehouse history, inferred members, or dimensional
  transformations.

### Ingestion and CDC

- Captures committed source changes.
- Preserves identifiers and source timestamps.
- May expose delivery delays, duplicates, replays, or ordering differences.
- Supplies metadata required for idempotency and event ordering.

### Warehouse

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

- The source schema and column definitions
- Normal business semantics
- The expected order lifecycle
- Published ingestion metadata and contracts
- Direct profiling of the generated source and landed data

During warehouse development they must not inspect:

```text
source_simulator/anomalies/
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

Before warehouse development begins:

1. Freeze the simulator version and configuration.
2. Generate the source dataset once.
3. Generate the private answer key.
4. Record a checksum of the answer key without exposing its contents.
5. Treat the generator's private directories as sealed.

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

# Olist Cloud Warehouse — Architecture

[**README**](../README.md) ·
[**Architecture**](architecture.md) ·
[**Architecture Decisions**](adr/README.md)

---

# 1. Purpose

This document describes the technical design of the Olist Cloud Warehouse.

The platform ingests a mutable operational PostgreSQL source into BigQuery, models it dimensionally with full temporal correctness, and orchestrates selective recomputation when late or retroactive information arrives.

Design principles:

- correctness under **time**, not merely under transformation;
- **idempotent** ingestion and recomputation;
- explicit **grain** at every layer;
- **least privilege** by default;
- **cost** as a design constraint, not an afterthought;
- decisions recorded with the trade-off accepted;
- deliberate boundaries around what is _not_ built.

The system is batch-oriented and sized for the Olist workload. It is not a generic distributed platform, and several decisions would change at larger scale — those are recorded rather than hidden.

---

# 2. Two systems, one boundary

The project contains two systems that must not be conflated.

```mermaid
flowchart LR
    subgraph SRC[Source system — sealed]
        SIM[Simulator]
        PRIV[Private schedules<br/>Answer key]
        PG[(ops_olist)]
    end

    subgraph WH[Warehouse system — blind]
        DLT[dlt]
        BQ[(BigQuery)]
        DBT[dbt]
        DAG[Dagster]
    end

    SIM --> PG
    PRIV -.-> SIM
    PG -->|only permitted read| DLT
    DLT --> BQ --> DBT --> DAG
```

The **source system** simulates a business. It owns operational state, normal mutations, and a small set of deliberate imperfections whose schedules are derived from a private seed and never written as literals.

The **warehouse system** consumes `ops_olist` and nothing else. It may not read `raw_olist`, may not read `simulator_control`, and may not inspect the private simulator modules or the answer key.

This boundary is what makes the project an exercise in **discovery** rather than in handling known cases. It is enforced by convention and directory discipline, not by access control — the honest characterisation is an obscurity barrier maintained deliberately.

## The replay contract

The warehouse ingests one committed simulated day at a time. It does not start from the finished 90-day database.

This is not a convenience. Loading the final state would collapse every intermediate version: a customer who moved twice would appear to have moved once, and the dimension history the warehouse exists to build would never form.

Each simulated day commits atomically with its progress marker. All writes on a day carry that day's technical timestamp. The extract uses the previous cutoff as an exclusive lower bound and the current cutoff as an inclusive upper bound — inclusive is required, because every row in a day shares a single timestamp.

On warehouse failure, the same cutoff is retried and the source does **not** advance. Advancing past a failed interval breaks the replay irrecoverably.

---

# 3. Data flow

```mermaid
flowchart TD
    PG[(PostgreSQL ops_olist)]
    GCS[(GCS landing bucket)]
    LAND[(BigQuery landing)]
    STG[dbt staging]
    SNAP[dbt snapshots]
    INT[intermediate models]
    DIM[dimensions]
    FCT[facts]
    AUD[impact audit]

    PG -->|dlt: updated_at cursor| GCS
    GCS -->|load job| LAND
    LAND --> STG
    STG --> SNAP
    SNAP --> INT
    INT --> DIM
    STG --> FCT
    DIM --> FCT
    FCT --> AUD
    AUD -.->|affected partitions| FCT
```

| Layer              | Grain                | Owner     | Responsibility                     |
| ------------------ | -------------------- | --------- | ---------------------------------- |
| `ops_olist`        | Operational rows     | Simulator | Current business state             |
| GCS landing        | Parquet files        | dlt       | Staging for load jobs              |
| BigQuery `landing` | Source-shaped tables | dlt       | Persistent landed source           |
| `staging`          | Source grain         | dbt       | Rename, cast, standardise          |
| snapshots          | Row version          | dbt       | System-time history                |
| `intermediate`     | Varies               | dbt       | Reusable transformation boundaries |
| `marts`            | Business grain       | dbt       | Dimensions and facts               |

Staging is deliberately **source-shaped**, not mart-shaped. Its job is to shield downstream models from ingestion-specific structure while preserving grain. Known source defects are not silently repaired there; they are classified and handled by policy.

---

# 4. Ingestion

## Incremental cursor plus merge

Two mechanisms solving two different problems:

```text
updated_at cursor   →  reduces WHAT is extracted
primary-key merge   →  determines HOW changed rows are written
```

Each of the five source tables uses `updated_at` as its incremental cursor and merges on its source primary key. A key that does not exist inserts; a key that exists updates.

The cursor is **technical** time, not business time. This matters: an order purchased in 2016 can be corrected on simulated day 40, and only a technical watermark catches it. A business-date cursor would miss every retroactive change.

## What this handles, and what it cannot

Handled: new rows, updates to existing rows, and soft deletes — because a soft delete sets `is_deleted` and advances `updated_at`, making it just another change.

**Not** handled: a hard delete removes the row entirely, so no watermark ever advances and the warehouse retains a phantom dimension member indefinitely. And a correction that fails to advance `updated_at` is invisible to any incremental query by construction.

Both are properties of the extraction strategy, not defects in the implementation. Detecting them requires periodic full reconciliation, or log-based CDC. This is the concrete argument for Debezium in a later phase, arrived at by hitting the limitation rather than by assuming it.

---

# 5. Temporal architecture

This is the core of the system.

## Four clocks

```text
address_effective_at        business-valid time — when it was true
updated_at                  source technical time — when the row changed
_dlt_loads.inserted_at      ingestion time — when we received it
snapshot observation time   warehouse time — when we recorded it
```

These answer different questions and are not interchangeable. Most temporal bugs come from silently substituting one for another.

## Snapshot strategy

dbt snapshots use the **timestamp** strategy against `updated_at`, producing system history aligned with the simulated calendar.

The `check` strategy was tested in parallel. It detects changes the watermark misses, but stamps validity with real execution time — which would place 2026 timestamps on 2018 history. Retained only as a documented experiment.

The trade-off accepted: the timestamp strategy is blind to any change that does not advance the watermark. That gap is real and is covered by reconciliation rather than by the snapshot.

## Why whole-row SCD2 was not enough

A snapshot versions the **whole row**. A new version might be caused by an email correction, an address move, or a deletion flag — `dbt_valid_from` and `dbt_valid_to` describe the validity of a row version, not of each attribute independently.

That becomes a problem when different attributes need different treatment:

| Attribute          | Treatment           | Reason                                                             |
| ------------------ | ------------------- | ------------------------------------------------------------------ |
| Address            | Bi-temporal history | Moves are real changes; old orders must resolve to the old address |
| Email              | Type 1              | Corrections mean the old value was never true                      |
| Identity / profile | Type 1, stable key  | Facts need a durable customer reference                            |

Hence the refactor: `dim_customer` holds stable identity and current profile; address history moved into its own bi-temporal dimension.

## Bi-temporal address history

Standard SCD2 appends knowledge when it arrives. It cannot retroactively reconstruct business-valid history — so a backdated correction produces a correct system sequence and a wrong business answer.

The model decomposes into a pipeline:

```text
stg_customers
    ↓
snap_customers                          whole-row system history
    ↓
int_customer_system_history             observed row versions
    ↓
int_customer_address_assertions         address-relevant assertions only
    ↓
int_customer_address_knowledge_states   one state per new assertion
    ↓
dim_customer_address_history            bi-temporal published dimension
```

**Assertions.** Not every snapshot version says something about address — an email-only change creates a row version that asserts nothing new about location. Treating it as an address assertion would fabricate a boundary. So address-relevant changes are extracted and the address-specific system interval is recomputed after filtering, so irrelevant versions do not create false gaps.

**Knowledge states.** Each new assertion creates a new state K. For each K, all assertions known by then are collected and collapsed into one coherent business-valid timeline: assertions superseded by later backdated ones are dropped, survivors are ordered by effective time, and business validity ranges are derived.

Forward change:

```text
A  Jan → Jun
B  Jun → Sep
X  Sep → current
```

Backdated correction arriving at K3:

```text
previous belief (K2)        new belief (K3)
A  Jan → Jun                A  Jan → Mar
B  Jun → current            X  Mar → current
```

K2 is preserved. Nothing is rewritten.

**Published grain:** one row per customer × business interval × knowledge state, answering _what address was valid on business date X, according to what we knew at system date Y?_

## Temporal integrity tests

The invariant that makes bi-temporal testing tractable:

```text
within one knowledge state   business intervals must be contiguous and non-overlapping
across knowledge states      business intervals may overlap
```

Overlap across states is not corruption — it is two different beliefs about the same period. Enforcing global non-overlap would be incoherent.

Tested on both axes: positive intervals, unique grain, contiguity within a state, exactly one open interval per state, and contiguous knowledge states per customer.

---

# 6. Dimensional model

## Dimensions

| Dimension                      | Type        | Note                                       |
| ------------------------------ | ----------- | ------------------------------------------ |
| `dim_customer`                 | Type 1      | Stable identity and current profile        |
| `dim_customer_address_history` | Bi-temporal | Business + knowledge time                  |
| `dim_product`                  | SCD2        | Category reclassification requires history |
| `dim_seller`                   | Type 1      | Seller history not currently required      |
| `dim_date`                     | Static      | Role-playing across five order date roles  |

Location attributes remain denormalised rather than forming a `dim_location`. Shipping address is a property of the order event and is snapshotted on the fact; a conformed location dimension would add a join without answering a question the current model cannot.

## Keys

Natural keys identify the business entity. Surrogate keys identify a **version** of it. Facts carry the durable entity key for stable joins and the version key where historical attribution matters.

## Facts

| Fact              | Grain              | Pattern               |
| ----------------- | ------------------ | --------------------- |
| `fct_order_items` | One purchased unit | Transaction           |
| `fct_orders`      | One order          | Accumulating snapshot |

`fct_orders` is an accumulating snapshot because lifecycle milestones fill in progressively as orders advance one state per simulated day — a genuinely different pattern from the immutable transaction grain.

Note the fan-out risk: an order can span multiple sellers, so at item grain `COUNT(*)` inflates order counts. Order-level measures require `COUNT(DISTINCT order_id)`, and totals across seller states legitimately exceed the order count.

## As-of resolution

Facts cannot join dimensions on business ID alone — that returns every historical version. Resolution uses business ID plus event timestamp against half-open intervals:

```sql
event_ts >= valid_from AND event_ts < valid_to
```

Half-open is required so a boundary timestamp matches exactly one version.

## The prehistory problem

Most facts predate the start of snapshot history. The first observed product version is Day 0; orders reach back to 2016. Roughly 112k of 114k product keys initially failed to resolve.

The tempting fix — backdating `valid_from` — falsifies the evidence and destroys the ability to say when the warehouse actually learned something.

Adopted instead:

> For facts predating observed SCD2 history, resolve to the earliest known dimension version as the best available historical approximation.

The fallback lives in **fact-resolution logic**, not in the snapshot. The dimension records what was observed; the fact records how resolution was chosen. Both remain auditable, and the assumption is documented rather than buried.

## Facts are preserved through unresolved joins

A fact that cannot resolve its dimension is **kept**, flagged, and monitored — not dropped. Dropping facts on a failed join silently deletes revenue and produces a warehouse that looks clean because it is lying.

---

# 7. Referential integrity as an eventual property

Because tables are extracted independently, a fact can arrive before its dimension. The source is consistent; the warehouse's view of it is briefly incomplete.

This forced a split:

| Class         | Meaning                           | Response            |
| ------------- | --------------------------------- | ------------------- |
| **Immediate** | Violation is a defect             | Fail the build      |
| **Eventual**  | Violation is expected temporarily | Monitor with an SLA |

Grain uniqueness and non-null keys are immediate. Fact-to-dimension resolution is eventual.

## Inferred members

When identity is known but attributes are not, the warehouse creates an inferred member — a placeholder dimension row completed when the real record arrives.

## Orphan classification

A failed join is not evidence of an orphan. It is evidence of a gap that may or may not close. The distinguishing signal is **age**:

```text
UNRESOLVED → PENDING / INFERRED → RESOLVED

           or, past SLA

PENDING → SUSPECTED ORPHAN → alert / quarantine
```

Classification comes from source contracts and elapsed time, not from guessing at the moment of failure. Lifecycle automation is deferred to the observability phase; the classification principle is implemented.

---

# 8. Orchestration

## Assets, not tasks

Dagster assets declare **what should exist**, not what to do. Dependencies are inferred from the graph, so lineage is the definition rather than a diagram maintained alongside it.

### Asset lineage

The implemented Dagster asset graph connects ingestion, dbt transformations, tests, and downstream analytical assets:

![Olist warehouse asset lineage](../olist_asset_lineage.svg)

dlt resources and dbt models both become assets. Initially the graph was disconnected — the two tools generated different asset keys for the same physical table. Mapping dbt source keys onto dlt-produced keys joined them:

```text
dlt customers
      ↓
stg_customers
      ├──→ dim_customer
      └──→ snap_customers
```

The lesson generalises: **the same physical table is not automatically the same logical asset.** Identity is a modelling decision.

## Quality gates

dbt tests surface as Dagster asset checks. A deliberate failure demonstrated the three-way distinction:

```text
dim_customer      materialised
quality check     failed
fct_order_items   blocked
```

Successful computation, successful materialisation, and passing quality are separate states. Recovery then began from the earliest invalid state — rebuilding only the blocked fact — rather than rerunning the pipeline from the top.

## Partitions

Three distinct concepts that can align but are not the same:

```text
Dagster partition    orchestration slice
business/event date  semantic meaning of the slice
BigQuery partition   physical storage optimisation
```

**Not everything is partitioned.** Landing, staging, snapshots, dimensions, and base facts are unpartitioned; daily analytical marts are partitioned where a slice is genuinely independent. Partitioning every asset because the pipeline runs daily is an execution setting masquerading as a modelling decision.

**Dynamic** partitions are used because the event-date set cannot be enumerated in advance — a backfilled historical order can introduce a business date the warehouse has never seen. A sensor detects new event dates and registers partitions automatically.

Rematerialisation is idempotent by delete-slice-then-insert.

---

# 9. Recovery and commit boundaries

A multi-tool pipeline is **not one distributed transaction**.

```text
dlt succeeds  →  state advanced, data committed
dbt fails     →  run marked failed
retry         →  dlt no-ops, dbt processes already-landed data
```

Each participant holds independent state:

| System   | State                                 |
| -------- | ------------------------------------- |
| Dagster  | Run and materialisation state         |
| dlt      | Extraction cursor and load checkpoint |
| BigQuery | Physically committed data             |
| dbt      | Analytical materialisations           |

The operational question is therefore not _did the pipeline fail?_ but **what was the last successfully committed state in each participating system?**

This works only because each step is independently idempotent: the cursor plus merge makes ingestion safe to repeat, and delete-then-insert makes partition rebuilds safe to repeat. Dagster can request a retry; it cannot make a non-idempotent computation safe.

---

# 10. Impact-driven selective backfill

The strongest operational pattern in the system.

## The problem

Naive orchestration assumes today's load affects today's partition. It does not. A load can carry a backdated order, a lifecycle update to a week-old order, or a correction with a business date months earlier.

## The mechanism

```text
dlt load
   ↓
ingestion_runs                  thin control table: which loads are ready
   ↓
audit_order_item_partition_impact
   ↓  reads _ingestion_load_id / _ingestion_row_id from staging
   ↓  maps changed keys to order_purchase_timestamp
affected event dates
   ↓
Dagster sensor
   ↓  registers missing partitions
   ↓  rematerialises existing affected partitions
   ↓  run keys include load IDs, so a date can rebuild for a later load
selective recomputation
```

In practice a single ingestion load was correctly traced to six distinct affected event dates spanning nearly a week.

## Why the control table is thin

`ingestion_runs` records only which loads are ready for impact evaluation. It deliberately does not become a consumer registry, a workflow engine, or a retry framework.

> Generic execution and state belong to the orchestrator. Domain-specific impact detection belongs near the data.

Building a homemade orchestration layer was considered and explicitly rejected.

## The mirror case

The same principle applies to dimension changes: new knowledge → which historical facts change interpretation → those event dates need restatement. The pattern is understood and the fact-side implementation exists; the dimension-side audit is deferred to the observability phase.

---

# 11. Data quality

Four independent mechanisms, deliberately not conflated:

| Mechanism          | Question                       | Implementation                   |
| ------------------ | ------------------------------ | -------------------------------- |
| Contracts          | Is the shape right?            | dbt model contracts              |
| Semantic tests     | Are the values right?          | Generic and singular dbt tests   |
| Reconciliation     | Was anything lost or invented? | Key-set comparison across layers |
| Temporal integrity | Is history coherent?           | Interval tests on both time axes |

**Key-set reconciliation, not counts.** Equal row counts do not imply equal entities. Comparing key sets catches substitution that counting cannot.

**Severity is a design choice.** Immediate invariants error; eventual invariants warn and are monitored.

Generic tests carry repeated structural logic — valid interval, non-overlap, grain uniqueness. Singular tests carry one-off business rules.

Great Expectations and Soda were evaluated and not adopted. dbt tests already surface as Dagster asset checks against the models they test; a second quality framework would add a parallel reporting surface without a capability the current stack lacks.

---

# 12. Infrastructure and security

Terraform owns **where data lives and who may touch it**. It provisions no compute and runs no workload.

| Resource                     | Purpose                                                                  |
| ---------------------------- | ------------------------------------------------------------------------ |
| GCS bucket                   | Landing zone, 30-day lifecycle, uniform access, public access prevention |
| `landing`, `landing_staging` | dlt output and merge workspace                                           |
| `staging`, `marts`           | dbt models                                                               |
| `sa-ingest`, `sa-transform`  | Workload identities                                                      |
| Billing budget               | Alerting at 50 / 90 / 100 percent                                        |
| Query quota                  | Hard daily cap on bytes billed                                           |

## Least privilege

| Identity       | GCS | `landing` | `landing_staging` | `staging` | `marts` |
| -------------- | --- | --------- | ----------------- | --------- | ------- |
| `sa-ingest`    | RW  | RW        | RW                | —         | —       |
| `sa-transform` | —   | R         | —                 | RW        | RW      |

Both hold `bigquery.jobUser` at project scope, which cannot be narrowed — BigQuery jobs are project-level resources. Everything else is dataset- or bucket-scoped.

Verified by **negative tests**: `sa-transform` cannot write to `landing`; `sa-ingest` cannot read `marts`. Proving what an identity cannot do is the half that catches a grant applied at the wrong scope.

## Credentials

No long-lived service-account keys. `google_service_account_key` writes private key material into Terraform state in plaintext; impersonation avoids it entirely.

```text
Developer account  →  impersonates  →  sa-ingest  →  short-lived token  →  GCP
```

Authentication (proving the caller acts as `sa-ingest`) and authorisation (whether `sa-ingest` may perform the action) stay separate concerns.

---

# 13. Cost

Guardrails were provisioned before any data moved — the one moment when a mistake costs nothing.

The daily query quota fired during exploratory investigation of product changes. That was the guardrail working, and it produced a genuine lesson: **validation and exploration have warehouse cost**, not just production queries.

Practices adopted in response: filter by latest load IDs, use watermark filtering, build delta audit models instead of re-scanning, prefer targeted queries over broad exploration.

## MERGE is not free

Incremental processing does not guarantee that only changed data is scanned. Both dlt and dbt may process a small delta while still requiring target-side work to locate matching rows. At scale this needs partitioning, clustering, merge predicates, and partition pruning — which is a different problem from "how much data arrived."

---

# 14. Known trade-offs

**Facts are tables, not incremental.** Full rebuilds are simple and correct at this scale; incremental adds state and failure modes, and historical FK logic may require recomputing old facts after a correction. This inverts once rebuild cost exceeds the complexity cost.

**The blindness boundary is convention, not access control.** Sealed directories and seed-derived schedules are an obscurity barrier maintained by discipline. Nothing technically prevents inspection.

**Some anomaly classes were implemented during development.** Inferred members, late-arriving dimensions and facts, and orphan classification were built by the developer rather than discovered blind. They demonstrate handling, not discovery, and the evaluation records them as such.

**The source cannot express hard deletes or CDC ordering.** A current-row batch source cannot expose overwritten intermediate states or vanished rows. Those cases are deferred to a CDC phase by design, not by omission.

**Cost benchmarking is limited by data volume.** At roughly 118k order items, BigQuery's minimum billed scan makes a partitioning before/after comparison unmeasurable. Meaningful cost work requires a larger dataset.

---

# 15. Deliberate boundaries

Not built, with reasons:

**No Kafka or CDC in this phase.** The source is a current-row batch system; simulating streaming would not create realistic event-time or ordering problems. Deferred to a phase built around log-based capture.

**No Spark.** Volume does not require distributed compute. Adding it would demonstrate a tool without solving a constraint.

**No Kubernetes or production Dagster deployment.** The focus is data-platform architecture, not cluster operations.

**No Terraform modules, workspaces, or remote state.** Single-environment scale; module abstraction would add indirection without reuse.

**No second data-quality framework.** Covered above.

**No homemade orchestration framework.** Consumer registries, generic retry frameworks, and workflow engines already exist. Building them would be scope disguised as engineering.

These boundaries exist so the project stays concept-driven rather than tool-driven.

---

# 16. Evaluation protocol

Before the answer key is opened, the following are recorded: ingestion behaviour, warehouse models, dimensional-history decisions, incremental and reconciliation logic, data-quality tests, detected issues, and written assumptions.

The reveal then classifies every case:

- correctly discovered and handled
- detected but mishandled
- missed
- normal records incorrectly flagged as problems
- modelling assumptions invalidated by the source

The first comparison is an **evaluation step, not an input to design**. A missed case is a finding, not a failure — the point of a blind protocol is to produce an honest measurement rather than a flattering one.

---

# 17. Related ADRs

Detailed rationale, alternatives, accepted costs, and revisit conditions are recorded separately in [`docs/adr/README.md`](adr/README.md).

This document describes **what the architecture is**. The ADRs describe **why it became that**.

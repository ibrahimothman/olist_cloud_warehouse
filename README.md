# Olist Cloud Warehouse

**[README](README.md)** ·
**[Architecture](docs/architecture.md)** ·
**[Architecture Decisions](docs/adr/README.md)**

A cloud data warehouse built on GCP that ingests a **mutable, deliberately imperfect operational source**, models it with full temporal correctness, and orchestrates selective recomputation when late or retroactive information arrives.

The distinguishing feature is how it was tested.

---

## The blind evaluation protocol

Most portfolio warehouses are built against a static, well-behaved dataset. Real warehouses are not, and the interesting engineering happens where data misbehaves.

So this project builds its own misbehaviour — and then hides it.

```text
1.  Load the public Olist e-commerce dataset into an immutable raw schema
2.  Reshape it into a mutable operational source (ops_olist)
3.  Write a simulator that runs 90 days of business activity against it
4.  Inject anomalies on seed-derived schedules, in sealed private modules
5.  Generate the data once, produce an answer key, checksum it, seal it
6.  Reset the database to Day 0
7.  Build the warehouse blind — one simulated day at a time
8.  Reveal the answer key only at the end
```

The warehouse developer knows the **capability classes** that exist (backdated corrections, duplicate identities, schema drift) but not which records, which dates, or how many. Every anomaly must be **discovered from the data**, exactly as it would be in production.

Final evaluation classifies each case as: correctly discovered and handled · detected but mishandled · missed · false positive · assumption invalidated.

Freeze record: `docs/freeze-record.md` — generator `1.0.0`, answer-key SHA-256 recorded, database at Day 0.

---

## Architecture

```mermaid
flowchart LR
    SIM[Source simulator<br/>90 simulated days]
    PG[(PostgreSQL<br/>ops_olist)]
    DLT[dlt<br/>incremental + merge]
    GCS[(GCS landing)]
    BQ[(BigQuery<br/>landing)]
    DBT[dbt<br/>staging → snapshots → marts]
    MARTS[(Dimensions<br/>and facts)]

    SIM -->|one day per commit| PG
    PG --> DLT
    DLT --> GCS
    GCS --> BQ
    BQ --> DBT
    DBT --> MARTS

    DAG[Dagster] -. orchestrates .-> DLT
    DAG -. orchestrates .-> DBT
    MARTS -->|impact audit| DAG
```

**Stack:** Terraform · GCP · BigQuery · GCS · dlt · dbt · Dagster · PostgreSQL · Docker

Infrastructure is entirely in Terraform. Ingestion is incremental with primary-key merge. Transformation is dbt. Orchestration is asset-based with partition-level recovery. Nothing is provisioned by hand.

---

## What this project demonstrates

**Temporal correctness**
Bi-temporal address history separating _what was true_ from _what we knew and when_. Standard SCD2 appends knowledge on arrival — it cannot retroactively reconstruct business-valid history when a correction is backdated. This warehouse can.

**Impact-driven recomputation**
Processing date and event date are different things. An audit model traces changed rows back through `_ingestion_load_id` to the business dates they actually affect, and a Dagster sensor rematerializes only those partitions. One ingestion load was correctly traced to six distinct affected event dates.

**Least-privilege infrastructure**
Two workload identities with dataset-scoped IAM, no long-lived keys, service-account impersonation only. Verified by **negative tests** — proving what each account _cannot_ do.

**Failure semantics across tool boundaries**
dlt, dbt, and BigQuery each hold independent state. A multi-tool pipeline is not one distributed transaction. The operational question is not "did the run fail" but "what was the last successfully committed state in each system."

**Decisions with costs attached**
Twenty architecture decisions, each recording the trade-off accepted and the condition under which it should be revisited.

---

## Three problems worth reading about

### A backdated correction that SCD2 could not represent

The source revealed a customer whose address changed with a business-effective date **two months before the warehouse learned about it**:

```text
observed address     Porto Alegre / RS
corrected address    Carapicuiba / SP
business effective   2018-08-15
system learned       2018-10-31
```

A dbt timestamp snapshot produces a correct _system_ sequence — Porto Alegre until Oct 31, Carapicuiba after — but the business truth says Carapicuiba applied from Aug 15. Orders placed in September resolve to the wrong city.

The fix was to decompose customer address into assertions, derive a **knowledge state** for each new assertion, and reconstruct a coherent business timeline at every knowledge state. The published dimension answers: _what address was valid on business date X, according to what we knew at system date Y?_

Both perspectives are preserved. Querying the same business date under two knowledge dates returns Porto Alegre and Carapicuiba respectively.

### 112,000 facts with no dimension to join to

Most orders predate the start of snapshot history — the first observed product version is Day 0, but orders go back to 2016. Roughly 112k of 114k product keys initially failed to resolve.

The tempting fix is to backdate `dbt_valid_from` to 1900. That falsifies the evidence.

Instead: facts predating observed history resolve to the earliest known dimension version, and the fallback lives in **fact-resolution logic**, not in the snapshot. The dimension records what was observed; the fact records how resolution was chosen. Those stay separable and auditable.

### Facts that arrive without a parent

Orders can land before their customer. The warehouse creates an **inferred member** — identity known, attributes pending — and completes it when the dimension arrives.

This forced a distinction between **immediate** invariants (violations are defects, fail the build) and **eventual** invariants (violations are expected temporarily, monitored with an SLA). A failed join is not evidence of an orphan; it is evidence of a gap that may or may not close.

---

## Repository

```text
terraform/          GCP infrastructure — buckets, datasets, IAM, quotas, budgets
ingestion/          dlt pipeline, incremental cursors, merge configuration
dbt/                staging, snapshots, intermediate, marts, tests
orchestration/      Dagster assets, partitions, sensors, jobs
source_simulator/   Mutable source generator (private modules sealed)
sql/                raw → ops baseline mapping
docs/               Architecture, ADRs, source contracts, freeze record
```

## Running it

```bash
# 1. Infrastructure
cd terraform && terraform init && terraform apply

# 2. Source at Day 0
python scripts/load_ops_olist.py

# 3. Advance one simulated day
python scripts/run_simulator.py

# 4. Ingest and transform that day
dagster job execute -j normal_pipeline_job
```

Repeat 3 and 4 to replay the calendar. Full detail in `[docs/replay-runbook.md](docs/replay-runbook.md)`.

---

## Status

The replay is deliberately incremental — the warehouse ingests one committed day at a time, because loading the finished 90-day database would collapse every intermediate state and make temporal history unobservable.

|                                                     |                               |
| --------------------------------------------------- | ----------------------------- |
| Infrastructure, ingestion, modelling, orchestration | Complete                      |
| Simulated calendar replayed                         | In progress                   |
| Source fingerprint verification                     | On replay completion          |
| Partitioning / clustering cost benchmark            | Open                          |
| Answer key reveal and evaluation                    | Sealed until replay completes |

Evaluation results will be published here once the answer key is opened.

---

## Documentation

| Document                                                                     | Contents                                                                               |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| **[Architecture](docs/architecture.md)**                                     | System design, temporal model, orchestration, recovery semantics, security, trade-offs |
| **[Architecture Decisions](docs/adr/README.md)**                             | Decisions, alternatives, accepted costs, revisit conditions                            |
| `[docs/source-mutation-spec.md](docs/source-mutation-spec.md)`               | Public source contract — normal simulator behaviour                                    |
| `[docs/anomaly-capability-spec.md](docs/anomaly-capability-spec.md)`         | Anomaly capability classes (no dates, counts, or identifiers)                          |
| `[docs/warehouse-capability-matrix.md](docs/warehouse-capability-matrix.md)` | Capabilities the source is designed to exercise                                        |
| `[docs/replay-runbook.md](docs/replay-runbook.md)`                           | Day-by-day replay protocol and extract cutoffs                                         |
| `[docs/freeze-record.md](docs/freeze-record.md)`                             | Frozen generator version and answer-key checksum                                       |
| `[docs/raw-data-audit.md](docs/raw-data-audit.md)`                           | Profiling of the original Olist data and its existing defects                          |

---

## Data

Brazilian E-Commerce Public Dataset by Olist. The original data is preserved unmodified in `raw_olist` and is never mutated; all simulated activity happens in a derived operational schema. Use remains subject to the dataset's licence terms.

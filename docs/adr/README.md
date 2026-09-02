# Architecture Decision Records

[**README**](../../README.md) ·
[**Architecture**](../architecture.md) ·
[**Architecture Decisions**](README.md)

---

Each record states the decision, the alternatives considered, **the cost accepted**, and the condition under which it should be revisited.

The cost line is the important one. A decision without a stated cost is usually a preference that has not been examined.

---

## Index

| #               | Decision                                                | Area           |
| --------------- | ------------------------------------------------------- | -------------- |
| [001](#adr-001) | Blind evaluation against a sealed source                | Method         |
| [002](#adr-002) | Build a mutable source from static public data          | Source         |
| [003](#adr-003) | Replay day by day, never load the finished database     | Source         |
| [004](#adr-004) | BigQuery as the warehouse                               | Infrastructure |
| [005](#adr-005) | Impersonation instead of service-account keys           | Security       |
| [006](#adr-006) | Dataset-scoped IAM instead of project-scoped            | Security       |
| [007](#adr-007) | Cost guardrails before first ingestion                  | Cost           |
| [008](#adr-008) | Technical watermark cursor plus primary-key merge       | Ingestion      |
| [009](#adr-009) | Timestamp snapshot strategy over check                  | Temporal       |
| [010](#adr-010) | Split customer identity from address history            | Modelling      |
| [011](#adr-011) | Bi-temporal address history                             | Temporal       |
| [012](#adr-012) | Product SCD2, seller Type 1                             | Modelling      |
| [013](#adr-013) | Bootstrap prehistoric facts without falsifying validity | Modelling      |
| [014](#adr-014) | Preserve facts through unresolved joins                 | Modelling      |
| [015](#adr-015) | Referential integrity as an eventual property           | Quality        |
| [016](#adr-016) | Facts as tables, not incremental models                 | Performance    |
| [017](#adr-017) | Partition selectively, using dynamic partitions         | Orchestration  |
| [018](#adr-018) | Impact audits drive selective backfill                  | Orchestration  |
| [019](#adr-019) | Keep the control plane thin                             | Orchestration  |
| [020](#adr-020) | dbt tests as asset checks; no second QA framework       | Quality        |
| [021](#adr-021) | Exclude the simulator from the asset graph              | Orchestration  |
| [022](#adr-022) | Denormalised location, no `dim_location`                | Modelling      |

---

<h2 id="adr-001">ADR-001 — Blind evaluation against a sealed source</h2>

**Status:** Accepted

**Decision.** Build the source simulator first, inject anomalies on seed-derived schedules inside sealed private modules, generate the dataset once, produce and checksum an answer key, reset to Day 0, and develop the warehouse without inspecting any of it.

**Why.** A warehouse built against known defects proves only that the developer can handle cases they already designed. The interesting skill is _discovery_ — noticing that something is wrong from the data alone. Sealing the source is the only way to test that honestly.

The developer knows the capability classes (backdated corrections, duplicate identity, schema drift) but not which records, which dates, or how many.

**Alternatives.** Use a static public dataset and accept that no discovery occurs. Or inject anomalies with known schedules and test handling only.

**Cost accepted.** Substantially more up-front work than the warehouse phase allocated. The boundary is convention rather than access control — nothing technically prevents inspection. Some classes were unavoidably implemented during warehouse development and are recorded as demonstrating handling rather than discovery.

**Revisit if.** The source is regenerated, which invalidates the freeze, the checksum, and any remaining blindness.

---

<h2 id="adr-002">ADR-002 — Build a mutable source from static public data</h2>

**Status:** Accepted

**Decision.** Preserve the Olist dataset unmodified in `raw_olist`, reshape it into a mutable `ops_olist`, and simulate 90 days of change on top.

**Why.** No public dataset exposes change history in a pipelineable form — extracts are point-in-time by definition. Without mutation there is no SCD2 to test, no late arrival, and no correction. Starting from real data keeps realistic distributions and genuine existing defects rather than inventing entities.

The one structural reshape: raw `customers` is one order-scoped snapshot per order; operational `customers` is one persistent person, with address chronology derived from order timestamps.

**Alternatives.** Fully synthetic data (no realistic distributions). Fully static public data (nothing changes).

**Cost accepted.** The mutations are authored by the same person who models them, so the model can be unconsciously fitted to the mess. Mitigated by using real entities, writing the mutation spec before designing the model, and sealing the schedules.

**Revisit if.** A source with genuine change history becomes available.

---

<h2 id="adr-003">ADR-003 — Replay day by day, never load the finished database</h2>

**Status:** Accepted

**Decision.** The warehouse ingests one committed simulated day at a time, from Day 0 forward.

**Why.** Loading the final 90-day state would collapse every intermediate version. A customer who moved twice would appear to have moved once, and the dimension history the warehouse exists to build would never form. History is created by _observing over time_, not by reading a final state.

**Cost accepted.** 90 sequential iterations rather than one load. Failure handling is strict — the source must not advance past an interval the warehouse failed to process, or the replay breaks irrecoverably.

**Revisit if.** Never, for this project. The constraint is the point.

---

<h2 id="adr-004">ADR-004 — BigQuery as the warehouse</h2>

**Status:** Accepted

**Decision.** BigQuery on GCP, single location, on-demand pricing.

**Why.** Generous free tier with no trial clock. Bytes-scanned pricing makes cost consequences immediately visible as a number rather than as a slow query, which suits a project where cost awareness is an explicit objective. No cluster to size or suspend.

**Alternatives.** Snowflake — more common in job specs, but a 30-day trial imposes a clock on a multi-week project. Databricks — brings Spark into a phase that does not need it.

**Cost accepted.** Bytes-scanned pricing punishes exploratory querying, which happened. GCS and BigQuery locations must match or loads fail late with unhelpful errors.

**Revisit if.** Targeting a market where Snowflake dominates, or when workload shifts to compute-bound rather than scan-bound.

---

<h2 id="adr-005">ADR-005 — Impersonation instead of service-account keys</h2>

**Status:** Accepted

**Decision.** No long-lived JSON keys. Local development authenticates as the developer and impersonates workload service accounts for short-lived credentials.

**Why.** `google_service_account_key` writes private key material into Terraform state in plaintext and leaves long-lived credentials on disk. Impersonation removes the artefact entirely.

**Cost accepted.** Extra setup, an additional IAM role to grant, and divergence from most tutorials — so debugging has fewer matching search results.

**Revisit if.** Deploying to an environment where workload identity federation replaces impersonation.

---

<h2 id="adr-006">ADR-006 — Dataset-scoped IAM instead of project-scoped</h2>

**Status:** Accepted

**Decision.** Two workload identities, with roles granted on individual datasets and buckets. Only `bigquery.jobUser` is project-scoped, because BigQuery jobs are project-level resources.

**Why.** `dataEditor` at project scope means the ingestion account can overwrite marts. Narrow scoping makes the blast radius of a compromised or buggy workload explicit.

Verified by **negative tests** — confirming `sa-transform` cannot write to `landing` and `sa-ingest` cannot read `marts`. Positive tests only prove a grant exists; negative tests prove it was applied at the right scope.

**Cost accepted.** More Terraform, and more permission errors during development. The tempting fix — a broad role with a note to tighten later — was deliberately refused.

**Revisit if.** Workload count grows enough that per-dataset grants become unmanageable, at which point groups or custom roles apply.

---

<h2 id="adr-007">ADR-007 — Cost guardrails before first ingestion</h2>

**Status:** Accepted

**Decision.** Billing budget with tiered alerts and a hard daily query quota, provisioned while the project was still empty.

**Why.** The only moment when a cost mistake is free is before any data exists. A budget alerts; a quota stops.

The quota subsequently fired during exploratory investigation — which was the guardrail working, and produced the lesson that **validation and exploration have warehouse cost**, not only production queries.

**Cost accepted.** A quota that fires mid-run looks like a bug and requires the discipline to raise it deliberately rather than reflexively.

**Revisit if.** dbt build cost legitimately exceeds the cap, at which point raise it with a measured justification.

---

<h2 id="adr-008">ADR-008 — Technical watermark cursor plus primary-key merge</h2>

**Status:** Accepted

**Decision.** Each source table extracts incrementally on `updated_at` and writes with `merge` on its primary key.

**Why.** Two mechanisms solving two problems — the cursor reduces _what_ is extracted, the merge determines _how_ changed rows are written. Using technical rather than business time is essential: an order purchased in 2016 can be corrected on simulated day 40, and only a technical watermark catches it.

Soft deletes are handled naturally, because they advance the watermark like any other change.

**Cost accepted.** Two structural blind spots. A hard delete removes the row, so no watermark advances and the warehouse keeps a phantom member. A correction that fails to advance `updated_at` is invisible by construction. Both require reconciliation or log-based CDC — this is the concrete argument for Debezium in a later phase, reached by hitting the limit rather than assuming it.

**Revisit if.** Hard deletes or missed-watermark corrections become material, which is the trigger for CDC.

---

<h2 id="adr-009">ADR-009 — Timestamp snapshot strategy over check</h2>

**Status:** Accepted

**Decision.** dbt snapshots use the `timestamp` strategy against `updated_at`. `check` snapshots retained only as a documented experiment.

**Why.** The source provides a trustworthy technical watermark, so system history stays aligned with the simulated calendar. The `check` strategy detects changes the watermark misses, but stamps validity with real execution time — placing 2026 timestamps on 2018 history, and making history irreproducible on replay.

**Cost accepted.** Blind to any change that does not advance the watermark. That gap is real, is documented, and is covered by reconciliation rather than by the snapshot.

**Revisit if.** Watermark reliability degrades, at which point `check` plus explicit validity columns becomes the better trade.

---

<h2 id="adr-010">ADR-010 — Split customer identity from address history</h2>

**Status:** Accepted · Supersedes an earlier whole-row SCD2 customer dimension

**Decision.** `dim_customer` holds stable identity and current profile as Type 1. Address history moves to a separate temporal dimension.

**Why.** A snapshot versions the **whole row**, so `valid_from`/`valid_to` describe a row version rather than each attribute independently. But attributes need different treatment: an address move is a real change requiring history, while an email correction means the old value was never true. Versioning both together produces address versions caused by email typos.

**Cost accepted.** More models and an extra join for address questions. Soft-delete state now lives on a Type 1 dimension, so "was this customer active at order time" is not directly answerable — a known limitation, recorded rather than hidden.

**Revisit if.** Deletion state or another profile attribute needs historical attribution, which would pull it into its own temporal dimension.

---

<h2 id="adr-011">ADR-011 — Bi-temporal address history</h2>

**Status:** Accepted

**Decision.** Model address as assertions, derive a knowledge state per assertion, and reconstruct a coherent business-valid timeline at each state. Publish with both business validity and knowledge validity.

**Why.** Standard SCD2 appends knowledge when it arrives; it cannot retroactively reconstruct business-valid history. The source contains a correction whose business-effective date preceded the warehouse learning about it by two months — a correct system sequence gave the wrong business answer for orders in between.

Two ordering axes must be tracked separately: when information was _learned_, and when it was _true_. They disagree precisely in the cases that matter.

The published dimension answers: _what address was valid on business date X, according to what we knew at system date Y?_

**Alternatives.** Plain SCD2 with a separate correction audit log — cheaper, but cannot reproduce a prior report. Overwrite on correction — loses the earlier belief permanently.

**Cost accepted.** Substantially more complex. Two validity axes, an intermediate assertion pipeline, and tests on both axes. dbt snapshots do not do this natively. The key invariant is counter-intuitive: business intervals must not overlap **within** a knowledge state, but may overlap **across** states, because those are different beliefs about the same period.

**Revisit if.** Applied to attributes where retroactive correction never occurs, where it is unjustified overhead.

---

<h2 id="adr-012">ADR-012 — Product SCD2, seller Type 1</h2>

**Status:** Accepted

**Decision.** `dim_product` keeps full SCD2 history. `dim_seller` is Type 1.

**Why.** Product category is the case with real stakes. Nothing on `order_items` records category at purchase time, so revenue-by-category **must** join to the dimension — and a Type 1 overwrite silently restates historical revenue under the new taxonomy, with nothing in the warehouse to contradict it.

Contrast with customer address, where the order carries its own shipping snapshot and provides an independent reconciliation path. Category has no such safety net, which is exactly why it needs history.

Seller history is not currently required by any analytical question.

**Cost accepted.** Seller relocation would silently restate seller-geography analysis. Acceptable while no such question exists; the asymmetry is deliberate rather than accidental.

**Revisit if.** Seller performance or geography over time becomes an analytical requirement.

**Note.** Type 2 can always be collapsed to a current-taxonomy view by joining the latest version. Type 1 discards the old values permanently. When uncertain, Type 2 is the recoverable choice.

---

<h2 id="adr-013">ADR-013 — Bootstrap prehistoric facts without falsifying validity</h2>

**Status:** Accepted

**Decision.** Facts predating observed snapshot history resolve to the earliest known dimension version. The fallback lives in fact-resolution logic; snapshot validity timestamps are never altered.

**Why.** Most orders predate Day 0 — roughly 112k of 114k product keys initially failed to resolve. Backdating `valid_from` would fix the join and destroy the ability to say when the warehouse actually learned something.

Separating the two keeps both auditable: the dimension records what was observed, the fact records how resolution was chosen.

**Cost accepted.** An explicit, documented assumption that the earliest observed version approximates prior reality. False whenever an attribute changed before observation began, and undetectable from within the warehouse.

**Revisit if.** History becomes available for the prehistoric period, or the assumption's error is measurable.

---

<h2 id="adr-014">ADR-014 — Preserve facts through unresolved joins</h2>

**Status:** Accepted

**Decision.** A fact that cannot resolve its dimension is kept, flagged, and monitored — never dropped.

**Why.** Dropping facts on a failed join silently deletes revenue and yields a warehouse that looks clean because it is lying. An unresolved join is a _known gap_, and a known gap is far more valuable than a quiet omission.

**Cost accepted.** Downstream consumers must handle unresolved dimension keys, and aggregates may include facts with incomplete attribution.

**Revisit if.** Never in this direction. If unresolved volume becomes material, the answer is fixing resolution, not dropping rows.

---

<h2 id="adr-015">ADR-015 — Referential integrity as an eventual property</h2>

**Status:** Accepted

**Decision.** Split invariants into **immediate** (violation is a defect, fail the build) and **eventual** (violation is expected temporarily, monitor with an SLA). Use inferred members when identity is known but attributes are late. Classify orphans by elapsed time, not by a failed join.

**Why.** Tables are extracted independently, so a fact can arrive before its dimension. The source is consistent; the warehouse's view is briefly incomplete. Failing the build on that would be failing on a race condition.

A failed join is not evidence of an orphan — it is evidence of a gap that may or may not close. Age distinguishes them: a temporary gap resolves on the next load, a true orphan never does.

**Cost accepted.** Two classes of test with different severities, plus SLA state to track. Inferred members are real rows that need completion logic and monitoring.

**Revisit if.** CDC removes the arrival-order ambiguity for a given relationship.

---

<h2 id="adr-016">ADR-016 — Facts as tables, not incremental models</h2>

**Status:** Accepted

**Decision.** `fct_order_items` and `fct_orders` materialise as tables. Full rebuild each run.

**Why.** Current volume makes rebuilds cheap. Incremental models introduce state and failure modes, and — more importantly — historical FK resolution may require recomputing _old_ facts after a dimension correction, which is exactly what incremental models are bad at.

Follows dbt's simple-first guidance: view or table first, incremental when cost justifies the complexity.

**Cost accepted.** Rebuild cost grows linearly and will eventually dominate. The decision is scale-dependent and stated as such.

**Revisit if.** Rebuild cost or duration exceeds the complexity cost of incremental logic — measured, not assumed.

**Related finding.** Incremental processing does not guarantee only changed data is scanned. Both dlt and dbt may process a small delta while still requiring target-side work to find matching rows. MERGE cost is a separate problem from arrival volume.

---

<h2 id="adr-017">ADR-017 — Partition selectively, using dynamic partitions</h2>

**Status:** Accepted

**Decision.** Landing, staging, snapshots, dimensions, and base facts are unpartitioned. Daily analytical marts are partitioned by event date, using **dynamic** partition definitions. Rematerialisation is idempotent by delete-slice-then-insert.

**Why.** Three concepts are routinely conflated: the Dagster partition (an orchestration slice), the business date (its semantic meaning), and the BigQuery partition (physical storage). They can align but are not the same thing.

Partitioning every asset because the pipeline runs daily is an execution setting masquerading as a modelling decision. An asset should be partitioned only where a slice is genuinely independent.

Dynamic rather than static because **the event-date set cannot be enumerated in advance** — a backfilled historical order can introduce a business date the warehouse has never seen. A sensor detects new dates and registers partitions automatically.

**Cost accepted.** Dynamic partitions require a sensor to stay current, and the partition grid is only as complete as the sensor's coverage.

**Revisit if.** The event-date range becomes bounded and known, at which point static partitions are simpler.

---

<h2 id="adr-018">ADR-018 — Impact audits drive selective backfill</h2>

**Status:** Accepted

**Decision.** An audit model traces changed rows via retained ingestion metadata to the business dates they actually affect. A Dagster sensor rematerialises only those partitions, with run keys incorporating load IDs so a date can rebuild again for a later load.

**Why.** Naive orchestration assumes today's load affects today's partition. It does not — a load can carry a backdated order, a lifecycle update to a week-old order, or a correction dated months earlier. In practice one ingestion load was traced to six distinct affected event dates.

> Processing date and affected business partition are different things.

**Alternatives.** Rebuild everything (correct, expensive, gets worse). Rebuild today only (cheap, silently wrong).

**Cost accepted.** Requires retaining ingestion metadata through staging and maintaining audit models alongside the transformation layer.

**Revisit if.** Rebuild-everything becomes cheaper than maintaining the audit — unlikely, and it moves the wrong way with growth.

**Deferred.** The mirror case — new dimension knowledge implying which historical facts need restatement — is understood and specified but not yet implemented.

---

<h2 id="adr-019">ADR-019 — Keep the control plane thin</h2>

**Status:** Accepted

**Decision.** `ingestion_runs` records only which loads are ready for impact evaluation. No consumer registry, no generic retry framework, no workflow engine.

**Why.**

> Generic execution and state belong to the orchestrator. Domain-specific impact detection belongs near the data.

Dagster already provides run state, retries, partition status, and dependency resolution. Rebuilding those would be scope disguised as engineering — the failure mode where a data project quietly becomes a worse orchestrator.

**Cost accepted.** A thin control table is a genuine coupling point between ingestion and the audit layer, and it does need maintaining.

**Revisit if.** Multiple independent consumers need per-consumer progress, which is the point at which a registry becomes justified rather than speculative.

---

<h2 id="adr-020">ADR-020 — dbt tests as asset checks; no second QA framework</h2>

**Status:** Accepted

**Decision.** Data quality is dbt contracts, generic tests, singular tests, and reconciliation, surfaced as Dagster asset checks. Great Expectations and Soda were evaluated and not adopted.

**Why.** dbt tests already run against the models they test and appear in the orchestrator against the correct asset. A second framework would add a parallel reporting surface without a capability the current stack lacks.

Four mechanisms are kept deliberately distinct: contracts (is the shape right), semantic tests (are the values right), reconciliation (was anything lost or invented), and temporal integrity (is history coherent).

Reconciliation compares **key sets**, not counts — equal counts do not imply equal entities.

**Cost accepted.** Foregoes GE's profiling and expectation-suite features, and the tooling is less recognisable on a CV than a named QA framework.

**Revisit if.** Data quality needs to span non-dbt assets, or profiling and distribution monitoring become requirements.

---

<h2 id="adr-021">ADR-021 — Exclude the simulator from the asset graph</h2>

**Status:** Accepted

**Decision.** The simulator advances via a driver script outside Dagster. The orchestrated pipeline begins at ingestion.

**Why.** The simulator is a **test harness driving a fake source**, not a pipeline stage. Modelling it as an asset would place a permanent fictional node in the lineage graph — and lineage is a description of the real system, not of the test setup.

**Cost accepted.** The replay loop is not fully automated; something outside Dagster must interleave advance and materialise.

**Revisit if.** Never. When the source becomes real, this node simply does not exist.

---

<h2 id="adr-022">ADR-022 — Denormalised location, no `dim_location`</h2>

**Status:** Accepted

**Decision.** Location attributes stay denormalised on customers, orders, and sellers. No conformed location dimension.

**Why.** Shipping address is a property of the order **event** — decided at purchase, never changed afterwards — so it belongs on the fact. A conformed dimension would add a join without answering a question the current model cannot.

This also clarified a subtler point: because the order carries its own shipping snapshot, customer address history provides an independent **reconciliation** path rather than unlocking a new question. Product category, with no fact-side snapshot, is the opposite case — see ADR-012.

**Cost accepted.** City and state strings are repeated, and the known noncanonical city values in the baseline are not centrally normalised.

**Revisit if.** Geography acquires attributes of its own (region, population, distance bands) that multiple entities need consistently.

---

## Deferred decisions

Understood and specified, not yet implemented. Recorded so the gap is deliberate rather than silent.

| Item                                       | Why deferred                                                                   |
| ------------------------------------------ | ------------------------------------------------------------------------------ |
| Dimension-side restatement audit           | Fact-side pattern proven; mirror case is understood and mechanical             |
| True-orphan lifecycle automation           | Classification principle implemented; state machine belongs with observability |
| Inferred-member SLA metrics                | Requires the observability layer                                               |
| Stale-report / restatement monitoring      | Requires lineage-aware impact tooling                                          |
| Partitioning and clustering cost benchmark | Needs a dataset large enough for BigQuery's minimum billed scan to be exceeded |
| Prometheus / Grafana, SLA dashboards       | Dedicated observability phase                                                  |
| Production Dagster deployment              | Out of scope for a single-environment project                                  |

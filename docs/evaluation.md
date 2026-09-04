## Blind Replay Evaluation

The source simulator was replayed day-by-day through **2019-01-15** without consulting the sealed answer key. Before reveal, both controls were verified:

- Final source-state fingerprint matched the frozen reference.
- Sealed answer-key checksum matched the freeze record.

This confirms that the warehouse was evaluated against the intended deterministic dataset and that the answer key had not changed.

### Results

| Capability                         | Injected Cases | Discovered & Handled | Missed | Key Finding                                                                                                                                                                                              |
| ---------------------------------- | -------------: | -------------------: | -----: | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Backdated customer changes         |              3 |                    2 |      1 | Bi-temporal customer-address modeling correctly handled cases examined during development, but the final replay did not operationally surface every occurrence.                                          |
| Duplicate customer identity        |              3 |                    0 |      3 | `customer_id` was treated as the stable customer identity; no entity-resolution mechanism existed to identify multiple source IDs representing the same customer.                                        |
| Incremental watermark completeness |              3 |                    0 |      3 | Changes that did not advance `updated_at` were invisible to timestamp-based incremental extraction.                                                                                                      |
| Backfilled historical facts        |              3 |                    0 |      3 | Base facts absorbed late records through full rebuilds, but the selective historical-rematerialization path was inactive during replay because `ingestion_runs` was omitted from the normal Dagster job. |
| Additive schema change             |              1 |                    0 |      1 | The nullable source column was tolerated without pipeline failure, but no schema-governance control surfaced the change.                                                                                 |
| **Total**                          |         **13** |                **2** | **11** |                                                                                                                                                                                                          |

**Blind anomaly discovery rate: 2 / 13 (15.4%)**

This percentage is an anomaly-detection result, not an overall project quality score. The project also demonstrated temporal modeling, incremental ingestion, dimensional history, late-arriving dimensions, inferred members, idempotent recovery, orchestration, partitioning, and selective-backfill design outside these thirteen sealed cases.

### Most Important Misses

#### 1. Incremental extraction trusted the source watermark too strongly

The ingestion design assumed that every relevant source mutation would advance `updated_at`.

The sealed cases included three customer changes where the business data changed while `updated_at` remained unchanged. Those records therefore did not cross the incremental watermark and were never delivered to the warehouse.

The important lesson is:

> A successful incremental run proves that all records satisfying the extraction predicate were processed. It does not prove that the predicate captured every source change.

A production implementation would require a stronger source contract, CDC/change-log semantics, periodic reconciliation, or another mechanism capable of detecting silent updates.

#### 2. Source identifiers were treated as business identity

Three cases created a second customer identifier representing an existing customer.

The warehouse generated stable customer keys from `customer_id`, so each identifier became a separate customer. No matching or entity-resolution layer existed.

The original assumption was therefore too strong:

> A stable source identifier is not necessarily the same thing as a stable real-world business identity.

A production design would require explicit identity rules and appropriate matching evidence rather than automatically treating identifier equality as person equality.

#### 3. Schema evolution was tolerated but not governed

A nullable `phone` column was added to the customer source during replay. The pipeline continued successfully.

This demonstrated useful ingestion resilience, but because downstream staging explicitly selected known fields and no schema-monitoring control existed, the source-contract change was not surfaced.

The lesson is:

> Schema compatibility and schema governance are different concerns.

An additive nullable column may be safe to ingest while still requiring an operational notification and an explicit decision about downstream adoption.

#### 4. A valid backfill design was not operationally connected

A load-impact mechanism had been implemented during development:

```text
dlt load
  → ingestion_runs
  → impact audit
  → Dagster sensor
  → affected historical partitions
  → selective rematerialization
```

However, `ingestion_runs` was accidentally omitted from the `normal_pipeline_job` used for the final replay.

As a result, the table remained empty and the impact sensor received no work during the blind run.

The full-rebuild base fact models still incorporated late historical rows, which partially masked the orchestration defect, but downstream historical partition recomputation was not triggered.

This produced an important operational lesson:

> A capability that exists in code but is absent from the production execution path does not exist operationally.

### What Worked Well

The strongest result was temporal modeling of backdated customer corrections.

During development, backdated address changes were independently discovered from warehouse behavior and led to a refactor from whole-row SCD2 customer history into:

- a stable Type 1 customer identity/profile dimension;
- system-time customer history;
- address assertions;
- knowledge states;
- a bi-temporal customer-address history dimension.

The resulting model distinguished:

```text
business-valid time
+
system/knowledge time
```

and could reproduce both what the warehouse believed historically and what it believes after receiving a backdated correction.

### Interpretation

The missed cases are retained as project results rather than rewritten after reveal.

The experiment showed that passing pipelines and passing dbt tests were insufficient to guarantee:

- incremental completeness;
- identity correctness;
- schema-change awareness;
- orchestration completeness.

Those gaps are the principal findings of the blind evaluation and define the next production-hardening steps.

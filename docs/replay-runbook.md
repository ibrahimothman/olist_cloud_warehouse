# Olist Source Replay Runbook

Status: Frozen public contract  
Created: 2026-08-23  
Generator: `1.0.0`

## Purpose

The warehouse learns temporal behavior by ingesting `ops_olist` after each
committed simulated day. It must not start from the finished 90-day database.

Related documents:

- `docs/source-mutation-spec.md`
- `docs/anomaly-capability-spec.md`
- `docs/warehouse-capability-matrix.md`
- `docs/ops_baseline.md`
- `docs/freeze-record.md`

This runbook does not disclose anomaly dates, identifiers, or answer-key
contents. The operator `seed_ref` used for the frozen runs is recorded only
on `docs/freeze-record.md`.

## Day 0

Day 0 is the reconciled baseline. No simulated day has been committed. After
freeze, that is the current database state.

| Field | Value |
| --- | --- |
| `committed_date` | none |
| `extract_cutoff` | `2018-10-17T23:59:59+00:00` |

Rebuild Day 0 only if you need to start over: `scripts/load_ops_olist.py`.
That also empties `simulator_control`. The frozen generator version and
answer-key checksum stay on `docs/freeze-record.md`.

## Advance one day

The safe default commits one simulated day and stops:

```text
python scripts/run_simulator.py
```

Equivalent: `python scripts/run_simulator.py --days 1`.

The CLI prints `committed_date`, the inclusive `extract_cutoff`, and
`next_date`. Use those values for the extract job. Do not read
`simulator_control` from the warehouse.

`--until-done` regenerates the rest of the calendar. It is not part of the
warehouse loop. Freeze generation used it. Warehouse work uses `--days 1`.
Those two paths match `source_fingerprint` on `docs/freeze-record.md`.
Prove it again after generator changes:

```text
python scripts/freeze_simulator.py --verify-replay
```

## Extract cutoff

Every `ops_olist` write on a simulated day uses that day's technical timestamp:
UTC midnight. Baseline rows use the Day 0 cutoff above.

For a committed simulated date `D`, the inclusive extract cutoff is `D` at
`00:00:00+00:00`.

An extract through the current cutoff includes every source row whose
`created_at` or `updated_at` is less than or equal to that timestamp.

An incremental extract uses the previous cutoff as an exclusive lower bound and
the current cutoff as an inclusive upper bound.

The Day 0 column list is not final. One additive nullable column appears later
in the run. Historical rows for that column stay null.

## Landing metadata

Record the following on every extract. These are warehouse-owned fields, not
source columns.

| Field | Meaning |
| --- | --- |
| `committed_date` | Public simulated date just committed, or empty on Day 0 |
| `extract_cutoff` | Inclusive source technical cutoff used for the extract |
| `extracted_at` | Warehouse clock when the extract ran |
| `extract_attempt` | Retry count for this cutoff |
| `row_counts` | Landed counts by table |

Do not store generator run identifiers, seeds, or private scenario codes in
landing metadata.

## Idempotent retry

A simulated day commits atomically with its progress marker. The source does
not move again until the next CLI invocation.

If the warehouse extract or transform for a cutoff fails:

1. Retry the same cutoff.
2. Do not run the simulator again.
3. Advance the source only after that interval has landed successfully.

Re-running the simulator after a warehouse failure advances `ops_olist` past
the failed interval and breaks the replay.

## Recommended loop

```text
start from the frozen Day 0 database
extract through the Day 0 cutoff
transform
for each remaining simulated day:
    advance the source by one day
    extract through the printed cutoff
    transform
    on failure, retry this cutoff and stop the loop
```

`scripts/replay.py` is that loop: one simulator day, then synchronous
`normal_pipeline_job`, then a CSV row in `replay_log.csv`. Log dates are
the simulator's printed `committed_date`, not `--start`. `--max-days`
(default 20) stops a batch before the daily query quota; run the same
command again to continue from the next simulator day. A failure stops
the process. Simulator and Dagster stdout for that simulated date are
appended to `replay_logs/YYYY-MM-DD.log` (also recorded in the CSV notes
column). Retry a failed warehouse cutoff with `--start <committed_date>
--pipeline-only`; do not advance the source again. Sensors stay out of
the driver.

## Blindness

Warehouse jobs may `SELECT` only from `ops_olist`. They must not query
`raw_olist` or `simulator_control`, and they must not inspect
`source_simulator/private/` or `validation/answer_key/`.

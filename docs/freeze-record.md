# Frozen Source Simulator

Status: Frozen  
Frozen: 2026-08-23  
Generator: `1.0.0`

This record is reveal-free. It does not contain anomaly dates,
identifiers, or answer-key contents.

Related documents:

- `docs/replay-runbook.md`
- `docs/source-mutation-spec.md`
- `docs/anomaly-capability-spec.md`
- `docs/warehouse-capability-matrix.md`

| Field | Value |
| --- | --- |
| `generator_version` | `1.0.0` |
| calendar | `2018-10-18` to `2019-01-15` (90 days) |
| `seed_ref` | `public-dev` |
| `answer_key_sha256` | `517f4a053be4f93c1ecf6e51e0e7eebaf4314ad7a5bd41da7b92b1ebefe2090e` |
| `source_fingerprint` | `0179910a581055cceb6b985481a1f09e41d2b3f541e8cefa6b552d45d902d76f` |
| database state | Day 0 baseline |

Two clean `--until-done` runs from the same baseline matched.
Ninety separate `--days 1` processes then matched the same
`answer_key_sha256` and `source_fingerprint`. The database was
reset to Day 0. Warehouse work starts there and advances one
day at a time. See `docs/replay-runbook.md`.

Prove it again with `python scripts/freeze_simulator.py --verify-replay`.

Do not open `validation/answer_key/` until evaluation.

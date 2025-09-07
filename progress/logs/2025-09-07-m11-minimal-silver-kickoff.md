# Progress Log — 2025-09-07 — m11-minimal-silver-kickoff

## Summary
Started M11: minimal silver on golden data. Added strict policy enforcement to `qedge data build-silver` (backward ASOF + ≤release_ts tolerance). Scaffolded a dependency-light backward ASOF join helper and a minimal market feature computer to support golden datasets without heavy deps.

## Changes Since Last Update
- Enforce `--asof backward` and `--tolerance ≤release_ts` in `data build-silver` (CLI raises on violations).
- New module: `src/qedge/data/joins/asof.py` with `backward_asof_join` (pure-Python over small records).
- New module: `src/qedge/features/market.py` with minimal features: `ret_1, ret_5, rv_20, dd_60, z_20`.
- Unit tests: `tests/unit/test_data_silver_enforcement.py` to assert policy enforcement and payload shape.
- Updated `MILESTONES.md`: M11 → in_progress.

## Plan Deltas
- None material. Implementation remains aligned with plan.md §5/§13. Full materialization on Parquet via Polars/DuckDB deferred to next step to keep deps minimal in this pass.

## Decisions
- Defer adding `polars/pyarrow` to base deps until we wire actual IO for silver materialization; keep pure-Python for golden tests now.

## Risks / Blockers
- Without `polars/pyarrow`, we cannot write Parquet silver outputs yet. Next step will either add optional deps or a thin adapter that is no-op under `--dry-run`.

## Next Actions
- Add tiny golden datasets (market bars + macro events) under `tests/data/golden` and corresponding schema checks.
- Implement minimal IO path to write `silver/features_market` partitions when not `--dry-run` (likely via Polars as optional dep).
- Extend CLI `features build` to actually compute and persist example features for the golden data.

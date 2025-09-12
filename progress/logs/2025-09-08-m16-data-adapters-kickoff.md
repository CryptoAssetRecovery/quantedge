# Progress Log — 2025-09-08 — m16-data-adapters-kickoff

## Summary
Kick off M16 implementation. Added offline-capable ingest adapters for Tiingo (EOD 1d) and Polygon (minute 1min) via a new `data ingest-run` CLI command. Implemented partitioned raw/ writes with manifests and created minimal fixtures for CI. Added unit tests to validate offline ingestion paths and outputs.

## Changes Since Last Update
- New CLI: `qedge data ingest-run` (offline fixtures supported via `--fixtures-dir`).
- New modules: `qedge.data.providers.tiingo` and `qedge.data.providers.polygon` with fixture loaders.
- Raw layout: `data_lake/raw/provider=<prov>/asset_class=equity/symbol=<sym>/timeframe=<tf>/date=YYYY-MM-DD/part-0000.(parquet|jsonl)`.
- Manifest: `data.ingest-run` manifests now recorded under `data_lake/registry/manifests`.
- Tests: Added unit tests for ingest-run (tiingo 1d, polygon 1min) with tiny CSV fixtures.

## Plan Deltas
- No deviations from `plan.md`; rate-limit/backoff guidance remains in planning stage and informs chunking windows. Network calls remain out-of-scope for CI (fixtures only at this stage).

## Decisions
- Use offline fixtures for CI-only ingestion to avoid network dependency; future online ingestion will reuse adapter interfaces.
- Keep `data ingest` as a planning/dry-run command; add `data ingest-run` for actual writes to avoid breaking existing behavior.

## Risks / Blockers
- Online ingestion not yet implemented; dependent on API keys and rate-limit strategy. Acceptable for M16 since fixtures are part of exit criteria.

## Next Actions
- Extend fixtures coverage to more symbols/timeframes as needed.
- Add small validations to ensure partition completeness per day/symbol.
- Prepare follow-on work for M17 (bronze schemas/cleaners) using outputs created here.


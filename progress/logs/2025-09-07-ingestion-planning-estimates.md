# Progress Log — 2025-09-07 — ingestion-planning-estimates

## Summary
Extended the ingestion planner to validate `--since` dates and include heuristic estimates for days and API call counts based on timeframe and symbols. Updated CLI validation and tests.

## Changes Since Last Update
- Planner: `IngestPlan` now includes `estimated_days` and `estimated_calls`.
- Planner: computes estimates using `since` (YYYY-MM-DD) and timeframe (`1d` vs intraday).
- CLI: `data ingest` validates `--since` format and raises a usage error on invalid dates.
- Tests: expanded `tests/unit/test_ingest_planning.py` with validation and estimate checks.

## Plan Deltas
None. Maintains non-invasive planning-only behavior.

## Decisions
- None new.

## Risks / Blockers
- Estimates are heuristic and provider-agnostic; acceptable for planning purposes.

## Next Actions
- Consider estimating partition counts and chunk sizes per provider limits.
- Move on to feature/planning scaffolds after ingest.


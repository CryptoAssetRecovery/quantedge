# Progress Log — 2025-09-07 — m15-costs-fees-scaffolding

## Summary
Implemented M15 (Costs/fees scaffolding). Added a loader for costs profiles from YAML and wired the `fees show` CLI to read the configured profile. `fees refresh` and `fees show` remain non-invasive stubs that emit a manifest and echo planning payloads, with no external fetches.

## Changes Since Last Update
- Added `src/qedge/execution/costs/profile.py` with `load_costs_profile()` (best-effort YAML reader with graceful fallback).
- Updated `fees show` to load the configured costs profile from `configs/validation/costs.yaml` using the profile name from `global.yaml` (`costs_profile`) and include summary info in the output payload.
- Left `fees refresh` as a stub that records a manifest only.

## Plan Deltas
- None. Matches `M15` exit criteria in `MILESTONES.md` and aligns with plan.md scaffolding constraints (no external IO).

## Decisions
- Keep YAML as the sole source of truth for costs profile in this phase; external fetches (IBKR/FINRA/exchanges) are deferred to a later milestone.

## Risks / Blockers
- None at this phase. Future implementation will need to reconcile fee sources and date-effective changes.

## Next Actions
- If desired, extend `fees show` to format a human-friendly table per instrument.
- Plan next milestone for external fee fetchers and versioned tables.


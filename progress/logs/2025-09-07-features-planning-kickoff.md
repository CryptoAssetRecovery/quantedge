# Progress Log — 2025-09-07 — features-planning-kickoff

## Summary
Started feature planning for `features build`: added a planner that resolves symbols/timeframes from configs, selects the market feature set per plan, and computes partition targets and estimates without I/O. Integrated into the CLI and added tests.

## Changes Since Last Update
- Code: `qedge.features.planning.compute_feature_build_plan` with defaults for market features and targets preview using `table_path`.
- CLI: `features build` now emits the structured plan instead of a minimal payload.
- Tests: `tests/unit/test_features_planning.py` validates market features, symbol resolution, and target paths.

## Plan Deltas
None. Planning-only behavior aligned with plan.md §2 and §5.

## Decisions
- None new.

## Risks / Blockers
- None — functions are pure and consult only local configs.

## Next Actions
- Extend to macro/mixed sets once their specs are defined.
- Consider a feature-set hash to tag outputs in the plan.


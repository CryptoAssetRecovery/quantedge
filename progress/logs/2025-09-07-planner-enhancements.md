# Progress Log — 2025-09-07 — planner-enhancements

## Summary
Extended the planning scaffolds: (1) ingest planner now includes provider-aware rate limit discovery, recommended chunk sizes by timeframe, and a coarse runtime estimate; (2) features planner now supports macro/mixed sets and emits a stable feature_set_id hash derived from config and targets.

## Changes Since Last Update
- Added rate_limit_per_min, recommended_chunk_days, and estimated_runtime_min to IngestPlan.
- compute_ingest_plan now reads provider rate limits from configs/data/providers.yaml and derives chunking heuristics per timeframe.
- Features planning supports default macro/mixed feature lists and computes feature_set_id via blake2b over a stable JSON payload.

## Plan Deltas
- None; aligns with plan.md §7 (Artifacts & hashing) and §2.2 (CLI surfaces). Blake3 is specified in plan; temporarily using blake2b for the scaffold to avoid adding a dependency at this stage.

## Decisions
- No new ADRs. ADR-0002 remains proposed; JSON logging will be adopted when the first flow needs structured logs.

## Risks / Blockers
- Heuristic runtime estimates are coarse and assume linear scaling with rate limits; may need refinement once real ingestion is wired.

## Next Actions
- Add a simple manifest writer for CLI dry-runs (path + inputs/outputs) per plan.md §7.
- Incorporate provider-aware pagination hints for intraday endpoints (e.g., bars-per-call caps where known).
- Begin wiring minimal content hashing utility to unify feature_set_id and future artifact hashes.


# Registry Promotion — State Transitions and Enforcement (M24)

This document summarizes the enforced rules and side‑effects for registry lifecycle changes implemented in M24.

## Status machine (advisory matrix)

Allowed transitions:

- draft → candidate
- candidate → bench, oos_verified
- bench → oos_verified
- oos_verified → canary
- canary → live, paused
- live → paused, retired
- paused → canary, live, retired
- retired → (terminal)

If an edge YAML exists with a current `status`, invalid transitions are blocked by the CLI with `note: "invalid transition"` and reasons echoed in the `gating.reason` string. When no YAML exists (fresh edge), transitions are permissive to keep earlier workflows/tests ergonomic; promotion still requires `QEDGE_ALLOW_MUTATIONS=1` and passes any applicable gates.

## Validation gates (canary/live)

Promotion to `canary` or `live` requires the latest validation report to meet thresholds from config (`selection_thresholds`):

- dsr_prob_median ≥ dsr_min
- spa_p_median ≤ spa_alpha
- dm_p_median ≤ dm_alpha

The gate evaluator prefers medians in `gold/<edge>/validation/report.json` (schema v1) and falls back to fold metrics under `fold=*` when the summary is missing.

## Artifact immutability and content‑addressed URIs

- `artifacts.validation_report_uri` and `artifacts.gold_table_uri` are immutable per `edge_id@version` once set.
- When promoting to `canary|live`, the CLI materializes the validation report into a content‑addressed store under `data_lake/registry/artifacts/validation_reports/` and records that URI. If a content‑addressed URI cannot be produced, promotion is rejected with `note: report_uri_not_content_addressed`.

## Events and snapshotting

- Every state change appends an event to the edge YAML with `ts`, `from`, `to`, optional `reason`, and `info` (medians, thresholds, report_uri when available).
- A registry snapshot JSON is written under `data_lake/registry/snapshots/` after successful mutations. If `QEDGE_SNAPSHOT_SIGNING_KEY` is set, snapshots include `sig_scheme=hmac_sha256`, `signature`, and `sig_key_id` over the canonical JSON payload.

## Environment guard

All mutating CLI operations are gated by `QEDGE_ALLOW_MUTATIONS=1`. Without this env var, operations are dry and return `allowed: false` with a note.


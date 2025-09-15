# ADR-0004 — Treat same-status registry promotions as idempotent

Status: accepted
Date: 2025-09-12

## Context
The registry CLI enforces an advisory transition matrix (e.g., draft→candidate, oos_verified→canary). After M24, tests that promote an edge to `canary` under the default `data_lake` began failing with `invalid_transition` when a prior run had already recorded the edge at `status: canary`. The transition validator treated `canary→canary` as invalid, which blocked the CLI despite validation gates passing. This made the CLI brittle to pre-existing state and caused unnecessary test flakiness.

## Decision
Allow idempotent transitions: when the current status equals the target status, validation returns allowed (no-op). This change is localized to `validate_transition` and leaves all other transition rules unchanged.

## Consequences
- Positive: Re-running a promotion to the same status is harmless; tests and operators are not penalized by pre-existing state. The CLI can still surface gating info while avoiding spurious `invalid_transition` notes.
- Neutral: No change to behavior for true invalid transitions (e.g., draft→live) or when no edge file exists.
- Risk: Slight divergence from a strictly-acyclic state machine; however, idempotency is common in CLIs and simplifies workflows.

## Alternatives Considered
- Keep strict invalidation for same-status transitions: rejected due to fragility and poor UX.
- Only ignore transitions for missing status in YAML: insufficient; the failure case had `status: canary` present.
- Make tests avoid the default `data_lake`: tests intentionally exercise defaults; better to make CLI idempotent.

## References
- Commit: allow idempotent transition in `src/qedge/registry/enforcement.py`
- Tests impacted: `tests/unit/test_registry_promotion_gates_m22.py`, `tests/unit/test_registry_promotion_uses_report_json_m23.py`


# Progress Log — 2025-09-07 — m14-kickoff-registry-schema

## Summary
Kicked off M14 (Registry scaffolding, phase 1): define minimal Pydantic models for edge registry entries and wire basic CLI stubs to the schema layer. Phase 1 is non-invasive: no mutations, just read/validate/list/show/snapshot stubs.

## Changes Since Last Update
- Planned schema module location under `src/qedge/registry/schema/` with `models.py` (Edge, EdgeStatus, Promotion, SnapshotIndex) and parsing helpers.
- No ADR required; conforms to plan.md §4 (registry) and §13 acceptance constraints.

## Plan Deltas
- None; scope aligns with M14 table: Pydantic models + CLI init/list/show/snapshot/diff stubs + basic rule checks (placeholder).

## Decisions
- Proceed with Pydantic v2 if available; fall back to dataclasses + type hints if import fails (keep CLI behavior stable).

## Risks / Blockers
- None immediate. Real edge YAMLs not yet present; tests will be added later to exercise schema validation.

## Next Actions
- Implement minimal `models.py` and a `schema.py` read helper.
- Update `registry` CLI to call schema where appropriate (non-mutating paths).
- Add unit tests in a follow-up to assert schema import and simple validation.


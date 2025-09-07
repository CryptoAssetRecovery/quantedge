# Progress Log — 2025-09-07 — optional-extras-and-milestone-complete

## Summary
Added the recommended optional extras for JSON logging (`[logging]` with structlog) and updated documentation. Marked the config validators and logging adapter milestones as completed.

## Changes Since Last Update
- Packaging: added `logging` extra in `pyproject.toml` with `structlog>=23.2`.
- Docs: README now documents installing `.[logging]` and enabling JSON logs via `QEDGE_LOG_FORMAT=json`.
- Milestones: M04 (config validators) and M06 (logging adapter scaffolding) marked completed.

## Plan Deltas
None. This follows ADR-0002 staged logging and plan §0 logging commitments.

## Decisions
- No ADR updates; ADR-0002 remains proposed pending first flow wiring.

## Risks / Blockers
- None added. JSON mode still optional and non-invasive.

## Next Actions
- Keep ADR-0002 proposed until the first non-trivial flow adopts JSON logging.
- Proceed toward catalog/registry scaffolds (M05).


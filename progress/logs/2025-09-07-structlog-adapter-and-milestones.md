# Progress Log — 2025-09-07 — structlog-adapter-and-milestones

## Summary
Scaffolded a logging adapter with optional JSON mode (structlog if available, stdlib fallback), added a non-invasive catalog handshake summary, updated milestones (completed CLI stubs; added upcoming milestones), and introduced validator tests for config and catalog warnings.

## Changes Since Last Update
- Logging: new `qedge.logging.adapter.init_logging` used by CLI; honors `QEDGE_LOG_FORMAT=json` when structlog is available; otherwise falls back to stdlib.
- Catalog: new `qedge.catalog.handshake.catalog_summary` for existence/parent/size metadata; injected into CLI context.
- CLI: wired adapter and catalog summary into `qedge.cli.main`.
- Milestones: marked M03 as completed; added M04–M06.
- Tests: added `tests/unit/test_cli_validators.py` for config key warnings, catalog parent warnings, and plain logging mode path.

## Plan Deltas
None. This is scaffolding only and remains non-invasive per plan.

## Decisions
- No new ADR; aligns with ADR-0002 staged logging approach.

## Risks / Blockers
- structlog not yet a dependency; JSON mode silently falls back to stdlib. This is expected until we adopt structlog per ADR-0002.

## Next Actions
- Optionally add structlog to extras and wire a switch in dev envs.
- Extend validator tests to include config-derived logging toggles once used.
- Keep building toward minimal table registry scaffolds.


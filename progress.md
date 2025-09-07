# Project Progress Ledger

This is the canonical, human-first overview of progress for QuantEdge. Detailed, dated entries live under `progress/logs/`. See AGENTS.md for process.

P25-09-07
- Summary: Completed M12 — content-hash helpers and content-addressed preview paths integrated into features planner and manifests; tests passing.

## Current Focus
- M10: CLI manifests everywhere — verify flow paths also emit manifests; expand coverage.

## Milestones (snapshot)
- Foundation documentation and tracking scaffolds: completed
- Repository skeleton and configs (from `plan.md §1–3`): completed
- CLI stubs (argument parsing only; plan.md §2): completed
- Config contracts + minimal validators: completed
- Logging adapter scaffolding: completed
- Catalog handshake + table registry scaffolds: completed

## Open Risks (snapshot)
- See `RISKS.md` for full details.

## Decisions Since Last Update
- ADR-0001: Adopt repository-wide progress tracking structure and conventions.
- ADR-0002: Logging approach for CLI and services — accepted.

## Logs
- 2025-09-07 – m11-complete: progress/logs/2025-09-07-m11-complete.md
- 2025-09-07 – m11-minimal-silver-kickoff: progress/logs/2025-09-07-m11-minimal-silver-kickoff.md
- 2025-09-07 – registry-snapshot-init: progress/logs/2025-09-07-registry-snapshot-init.md
- 2025-09-07 – mlflow-milestone-progress: progress/logs/2025-09-07-mlflow-milestone-progress.md
- 2025-09-07 – catalog-init-milestone: progress/logs/2025-09-07-catalog-init-milestone.md
- 2025-09-07 – content-hash-and-flow-scaffolds: progress/logs/2025-09-07-content-hash-and-flow-scaffolds.md
- 2025-09-07 – manifest-enrichment-and-ca-helper: progress/logs/2025-09-07-manifest-enrichment-and-ca-helper.md
- 2025-09-07 – manifest-writer-and-hash-utils: progress/logs/2025-09-07-manifest-writer-and-hash-utils.md
- 2025-09-07 – kickoff: progress/logs/2025-09-07-kickoff.md
- 2025-09-07 – cli-stubs: progress/logs/2025-09-07-cli-stubs.md
- 2025-09-07 – cli-tests: progress/logs/2025-09-07-cli-tests.md
- 2025-09-07 – cli-help-config-adr: progress/logs/2025-09-07-cli-help-config-adr.md
- 2025-09-07 – structlog-adapter-and-milestones: progress/logs/2025-09-07-structlog-adapter-and-milestones.md
- 2025-09-07 – optional-extras-and-milestone-complete: progress/logs/2025-09-07-optional-extras-and-milestone-complete.md
- 2025-09-07 – catalog-registry-scaffold: progress/logs/2025-09-07-catalog-registry-scaffold.md
- 2025-09-07 – ingestion-planning-kickoff: progress/logs/2025-09-07-ingestion-planning-kickoff.md
- 2025-09-07 – ingestion-planning-estimates: progress/logs/2025-09-07-ingestion-planning-estimates.md
- 2025-09-07 – features-planning-kickoff: progress/logs/2025-09-07-features-planning-kickoff.md
- 2025-09-07 – planner-enhancements: progress/logs/2025-09-07-planner-enhancements.md
- 2025-09-07 – m13-begin-implementation: progress/logs/2025-09-07-m13-begin-implementation.md
- 2025-09-07 – m13-wrap-up: progress/logs/2025-09-07-m13-wrap-up.md

## Next Steps
- Implement deeper content-addressed paths for feature outputs (M12).
- Add schema validation (Pandera) for silver tables and macro event joins in a subsequent milestone.
- Expand golden coverage to multiple symbols/timeframes.
- 2025-09-07 – m12-begin-implementation: progress/logs/2025-09-07-m12-begin-implementation.md

# Project Progress Ledger

This is the canonical, human-first overview of progress for QuantEdge. Detailed, dated entries live under `progress/logs/`. See AGENTS.md for process.

P25-09-10
- Summary: Completed M21 — triple-barrier core implemented, labels written to gold/<edge>/labels with CA copy, unit tests on synthetic series, CLI supports golden and lake-backed runs with auto-discovery; registry writeback added.

## Current Focus
- M22: Validation harness — CPCV with purge/embargo; DSR/SPA/DM; per-fold metrics saved; MLflow params/tags.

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
- 2025-09-10 – m21-complete: progress/logs/2025-09-10-m21-complete.md
- 2025-09-10 – m21-refinements: progress/logs/2025-09-10-m21-refinements.md
- 2025-09-10 – m21-kickoff: progress/logs/2025-09-10-m21-kickoff.md
- 2025-09-08 – m20a-complete: progress/logs/2025-09-08-m20a-complete.md
- 2025-09-08 – m20-kickoff: progress/logs/2025-09-08-m20-kickoff.md
- 2025-09-08 – m18-complete: progress/logs/2025-09-08-m18-complete.md
- 2025-09-08 – m18-impl-join-and-tests: progress/logs/2025-09-08-m18-impl-join-and-tests.md
- 2025-09-08 – m18-kickoff: progress/logs/2025-09-08-m18-kickoff.md
- 2025-09-08 – m19-impl-and-tests: progress/logs/2025-09-08-m19-impl-and-tests.md
- 2025-09-08 – m19-complete: progress/logs/2025-09-08-m19-complete.md
- 2025-09-08 – m19-kickoff: progress/logs/2025-09-08-m19-kickoff.md
- 2025-09-08 – m17-complete: progress/logs/2025-09-08-m17-complete.md
- 2025-09-08 – m17-impl-schemas-transforms: progress/logs/2025-09-08-m17-impl-schemas-transforms.md
- 2025-09-08 – m17-kickoff: progress/logs/2025-09-08-m17-kickoff.md
- 2025-09-08 – m16-complete: progress/logs/2025-09-08-m16-complete.md
- 2025-09-08 – m16-data-adapters-kickoff: progress/logs/2025-09-08-m16-data-adapters-kickoff.md
- 2025-09-07 – m15-costs-fees-scaffolding: progress/logs/2025-09-07-m15-costs-fees-scaffolding.md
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
- 2025-09-07 – m10-manifests-coverage-and-bugfixes: progress/logs/2025-09-07-m10-manifests-coverage-and-bugfixes.md
- 2025-09-07 – m14-kickoff-registry-schema: progress/logs/2025-09-07-m14-kickoff-registry-schema.md
- 2025-09-07 – m10-complete: progress/logs/2025-09-07-m10-complete.md
- 2025-09-07 – m14-registry-cli-wiring: progress/logs/2025-09-07-m14-registry-cli-wiring.md
- 2025-09-07 – m14-complete: progress/logs/2025-09-07-m14-complete.md

## Next Steps
- Integrate label materialization with silver features (per plan.md §5.5) and enforce schema.
- Add deterministic label checks across specific indices and broaden synthetic scenarios.

## Logs
- 2025-09-07 – next-milestones-e2e-alpha: progress/logs/2025-09-07-next-milestones-e2e-alpha.md

# Milestones

Milestones align to `plan.md` and are tracked at a deliverable level. We intentionally avoid strict owners/dates to support async, agentic execution. Status values: `planned | in_progress | blocked | completed | deferred`.

| ID | Milestone | Exit Criteria | Status |
| -- | --------- | ------------- | ------ |
| M01 | Foundation docs & tracking scaffolds | AGENTS.md, progress ledger, templates, ADR-0001 present | completed |
| M02 | Repo skeleton & configs (docs only) | Directories and YAML specs per plan.md §1–3, no code | completed |
| M03 | CLI stubs (argument parsing only) | CLI surfaces per plan.md §2, prints plan (dry-run), packaging entry point | completed |
| M04 | Config contracts + minimal validators | Read-only parse and warn on missing keys; no side effects | completed |
| M05 | Catalog handshake + table registry scaffolds | Non-invasive catalog presence and metadata checks; stub interfaces | completed |
| M06 | Logging adapter scaffolding | structlog JSON adapter behind a switch; stdlib fallback | completed |
| M07 | DuckDB catalog initialized | data_lake/catalogs/quantedge.duckdb exists; minimal logical views defined | completed |
| M08 | MLflow experiment created | Local tracking_uri initialized; default experiment available; CLI/flows can log runs | completed |
| M09 | Registry snapshot init | Signed empty snapshot written under data_lake/registry/snapshots with manifest of zero edges | completed |
| M10 | CLI manifests everywhere | All CLI subcommands emit manifest.json in dry-run with run_id, inputs, target context | in_progress |
| M11 | Minimal silver on golden data | Synthetic/golden datasets validate schemas + strict backward ASOF joins; example features materialized | completed |
| M12 | Content-hash helper + CA paths | Hash functions for artifacts and integration to compute content-addressed output paths (previews) | in_progress |
| M13 | Prefect flow skeleton + JSON logs | First flow emits JSON logs end-to-end; ADR-0002 flipped to accepted | planned |
| M14 | Registry scaffolding (phase 1) | Pydantic models; CLI: init-edge, list, show, snapshot, diff; basic rule checks | planned |
| M15 | Costs/fees scaffolding | Load costs profile YAML; fees show/refresh stubs; no external fetch yet | planned |

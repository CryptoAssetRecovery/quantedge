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
| M10 | CLI manifests everywhere | All CLI subcommands emit manifest.json in dry-run with run_id, inputs, target context | completed |
| M11 | Minimal silver on golden data | Synthetic/golden datasets validate schemas + strict backward ASOF joins; example features materialized | completed |
| M12 | Content-hash helper + CA paths | Hash functions for artifacts and integration to compute content-addressed output paths (previews) | completed |
| M13 | Prefect flow skeleton + JSON logs | First flow emits JSON logs end-to-end; ADR-0002 flipped to accepted | completed |
| M14 | Registry scaffolding (phase 1) | Pydantic models; CLI: init-edge, list, show, snapshot, diff; basic rule checks | completed |
| M15 | Costs/fees scaffolding | Load costs profile YAML; fees show/refresh stubs; no external fetch yet | completed |
| M16 | Data adapters + raw ingest | Tiingo EOD + Polygon minute adapters write partitioned raw/ with manifests; offline fixtures for CI; rate-limit/backoff aware plans; unit tests | completed |
| M17 | Bronze cleaners + schemas | Pandera schemas for OHLC/macro; bronze typing/cleaning; minute→hourly resample; unit tests on tiny golden data | completed |
| M18 | Silver ASOF join (leak-safe) | Backward ASOF joins with release_ts bound; golden tests around release windows; CLI enforces policy (no nearest) | completed |
| M19 | Feature builders (Polars/DuckDB) | Market feature set materialized to silver with feature_set_id + content hashes; targets previewed via CA paths; tests | completed |
| M20 | Motif miner (CPU path) | Matrix profile windows 20/60/120 (CPU/STUMPY or SCAMP-CPU); cohort extraction; small-N surrogate significance; gated output under gold/ | completed |
| M20a | Checkpoint: run miner checkpoint | Execute end-to-end subset (raw→silver→features→mine) on golden/recorded data; CI test validates artifacts exist and hashes logged | completed |
| M21 | Triple-barrier labeling | Vol horizon/PT/SL/timeout; labels written to gold/<edge>/labels; unit tests on synthetic series | completed |
| M22 | Validation harness (see docs/milestones/M22-Validation-Harness.md) | CPCV with purge/embargo; DSR, SPA, DM vs baseline; per-fold metrics saved; MLflow params/tags recorded; HTML report; registry gates enforced; unit tests | completed |
| M23 | Enhanced validation reporting (see docs/milestones/M23-Enhanced-Validation-Reporting.md) | HTML report with visuals (equity/drawdown/distribution), gate overlays, machine-readable report.json, optional comparison mode, MLflow artifacts, and deterministic snapshot tests on golden fixtures | completed |
| M24 | Registry enforcement (see docs/milestones/M24-Registry-Enforcement.md) | promote checks last report passes; immutable URIs per edge@version; signed snapshot on state change | completed |
| M25 | Paper simulation (see docs/milestones/M25-Paper-Simulation.md) | Router stubs emit fills + IS/slippage under gold/execution; hourly/eod cadence; reconcile writes day summary; tests | completed |
| M26 | Monitoring lite (see docs/milestones/M26-Monitoring-Lite.md) | Degradation rules applied; auto-pause updates status and writes snapshot; unit tests for rule triggers | completed |

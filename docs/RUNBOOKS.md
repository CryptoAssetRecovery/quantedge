# Runbooks (skeleton)

Operational checklists for routine flows (ingest, features, mine, validate, paper, monitor). To be filled as CLI stubs solidify.

## Validation Report (v0)

- Run validation to generate fold metrics and returns
  - `PYTHONPATH=src python -m qedge.cli validate run --edge-id <edge_id> [--folds N --purge P --embargo E]`
- Generate the enhanced report
  - `PYTHONPATH=src python -m qedge.cli validate report --edge-id <edge_id> --include-plots --emit-json`
  - Artifacts: `data_lake/gold/<edge_id>/validation/report.html` and `report.json`
- Optional comparison against previous run/file
  - `PYTHONPATH=src python -m qedge.cli validate report --edge-id <edge_id> --compare <path/to/report.json|mlflow_run_id>`
- Promotion gates (uses report.json medians when present)
  - `QEDGE_ALLOW_MUTATIONS=1 PYTHONPATH=src python -m qedge.cli registry promote --edge-id <edge_id> --to canary`
  - On success, registry edge YAML is updated and a snapshot is written under `data_lake/registry/snapshots/`. Set `QEDGE_SNAPSHOT_SIGNING_KEY` to sign snapshots.

## Registry Lifecycle (M24)

- Promote edge lifecycle status (gated for canary/live):
  - `QEDGE_ALLOW_MUTATIONS=1 python -m qedge.cli registry promote --edge-id <edge_id> --to <candidate|bench|oos_verified|canary|live>`
  - For `canary|live`, medians from `report.json` are compared to thresholds in `configs/global.yaml` (`selection_thresholds`).
  - CLI records `artifacts.validation_report_uri` if found and appends an event to the edge YAML.
- Pause or retire an edge:
  - `QEDGE_ALLOW_MUTATIONS=1 python -m qedge.cli registry pause --edge-id <edge_id> [--reason <text>]`
  - `QEDGE_ALLOW_MUTATIONS=1 python -m qedge.cli registry retire --edge-id <edge_id> [--reason <text>]`
  - Both commands write a registry snapshot.

## Paper Execution (M25)

- Simulate paper fills for one or more edges:
  - `PYTHONPATH=src python -m qedge.cli paper run --edges <edge1,edge2> --router ibkr --cadence hourly`
  - or target all live/canary via registry: `... paper run --book all-live`
  - Artifacts are written under `data_lake/gold/execution/day=YYYY-MM-DD/router=<router>/`:
    - `orders.{parquet|jsonl}`, `fills.{parquet|jsonl}`, `is_slippage.{parquet|jsonl}`
    - Content-addressed copies under `data_lake/gold/execution/_content/`
- End-of-day reconciliation:
  - `PYTHONPATH=src python -m qedge.cli paper reconcile --date YYYY-MM-DD`
  - Writes `day_summary.{parquet|jsonl}` and content-addressed copy.
  - P&L proxy: marks fills to decision_ref_px from is_slippage (mid reference), aggregates per edge/symbol; reports avg IS/slippage bps.
  - `paper run --cadence eod` triggers reconciliation automatically when not `--dry-run`.

## Monitoring (M26)

- Evaluate degradation rules for live/canary edges and auto-pause on breach:
  - `PYTHONPATH=src python -m qedge.cli monitor run --edges live`
  - Optional overrides: `--rules path/to/rules.yaml` (keys under `degrade_on:`)
  - Defaults come from each edge YAML under `monitoring.degrade_on` with `action: auto_pause` and `cooldown_days`.
  - On breach and when `QEDGE_ALLOW_MUTATIONS=1`, the edge status is set to `paused` and a registry snapshot is written under `<lake_root>/registry/snapshots/`.

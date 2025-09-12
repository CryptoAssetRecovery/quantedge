## 0) Top‑level commitments (non‑negotiable)

* **Python:** 3.11+
* **Data lake:** Parquet over local/object storage, accessed via **Polars + DuckDB** (no heavyweight DB required).
* **Orchestration:** **Prefect 2.x** (local agent).
* **Distributed runtime:** **Ray** (single node now, multi‑node capable).
* **GPU:** **SCAMP** for Matrix Profile; CuPy used by miners as needed (only in GPU image).
* **Tracking:** **MLflow** for runs & artifacts; all “gold” tables and reports also saved in the lake with content hashes.
* **Config:** YAML (+ validation via Pydantic in code later).
* **Logging:** JSON lines via structlog; trace IDs tie CLI → flow → artifact.

---

## 1) Repository skeleton (monorepo)

```text
quantedge/
  README.md
  LICENSE
  pyproject.toml                # project metadata; extras: [gpu]
  .env.example                  # TIINGO_KEY=..., POLYGON_KEY=..., FRED_KEY=...
  .gitignore
  .pre-commit-config.yaml       # (black/ruff/isort/yamllint – install later)

  docker/
    base/Dockerfile             # CPU image (Python, Polars, DuckDB, MLflow, Prefect, Ray)
    gpu/Dockerfile              # CUDA image (adds CuPy, SCAMP, NVIDIA runtime)
    compose.yaml                # MLflow + MinIO (optional) + Grafana/Prometheus (optional)

  infra/
    compose/                    # docker-compose profiles (dev, gpu, tracking)
    k8s/                        # (optional) manifests for later cluster use

  configs/
    global.yaml                 # global toggles and paths (see §3.1)
    data/
      providers.yaml            # API/provider endpoints, rate limits (see §3.2)
      symbols.yaml              # universes by asset class, timeframes
      futures_roll.yaml         # continuous series roll rules (see §3.3)
      calendars.yaml            # exchange sessions & macro release times
    schedules/
      nightly.yaml              # ingest/build cadence
      intraday.yaml             # hourly feature refresh window
      events.yaml               # 08:30 ET macro hooks
    validation/
      defaults.yaml             # CV folds, embargo/purge, DSR/SPA/DM thresholds
      costs.yaml                # fee tables, slippage model params

  data_lake/
    raw/                        # write-once pulls (provider=.../asset_class=.../symbol=.../date=...)
    bronze/                     # cleaned, typed; one series per file
    silver/                     # as-of aligned feature-ready (market, macro, mixed)
    gold/                       # modeling tables per edge/version/fold
    registry/
      edges/                    # YAML edge definitions (see §4)
      snapshots/                # signed snapshots of registry index
    catalogs/                   # DuckDB catalogs + SQL views

  src/
    qedge/
      __init__.py               # (placeholder)
      cli/                      # command entry points (Typer/Click)
      catalog/                  # DuckDB/Polars table registry abstraction
      data/
        providers/              # adapters: tiingo, polygon, fred/alfred, bls, bea, (databento opt)
        transforms/             # OHLCV validation, resampling, futures roll construction
        joins/                  # ASOF joins (backward), release timestamp rules
        quality/                # schema checks (Pandera) and expectations
      features/
        market/                 # returns, vol, drawdown, z-scores
        macro/                  # YoY, 3m ann., standardized deltas, event flags
        mixed/                  # MIDAS & U-MIDAS feature builders
      miners/
        motif/                  # SCAMP pipelines + cohort summarizers
        spreads/                # ADF/Johansen + Gregory–Hansen, half-life, stability
        nonlinear/              # dCor/HSIC w/ time-series-valid p-values
        diagnostics/            # wavelet coherence gate (sig. + COI)
      labeling/
        triple_barrier/         # barrier calibration per symbol/regime, meta-label hooks
      validation/
        cv/                     # purged/embargoed rolling CV, CPCV
        multiple/               # DSR, SPA/Reality Check
        tests/                  # DM, MCC/Brier, IS and slippage comparisons
      registry/
        schema/                 # Pydantic models (later) mirroring §4 YAML
        storage/                # read/write registry, indexing, signing
        promotion/              # go/no-go evaluator, state transitions
      execution/
        costs/                  # IBKR, exchange/NFA, TAF, Section-31 calculators
        slippage/               # half-spread + impact, Almgren–Chriss params
        routers/                # IBKR/FCM paper adapters, order templates
      reporting/
        build/                  # HTML/PDF reports, fold-by-fold summaries
        monitor/                # dashboards + degradation checks
      logging/                  # structlog/OpenTelemetry glue
      utils/                    # env, hashing, idempotence, timezones

  tests/
    data/                       # golden datasets (synthetic macro release, tiny OHLC)
    unit/
    integration/
    performance/

  notebooks/                    # EDA only (kept out of CI)
  docs/
    ARCHITECTURE.md             # this spec + diagrams
    RUNBOOKS.md                 # daily/weekly/monthly
    STYLE.md                    # data & code style guides
  scripts/
    refresh-fees.sh             # fetch latest Section-31/TAF/IBKR schedules (plans only)
    reindex-registry.sh         # rebuilds registry index
    backfill.sh                 # controlled backfills
```

---

## 2) CLI surface (no code—spec only)

**Binary:** `qedge` (installed via `pipx` or `poetry run qedge`)

### 2.1 Global options

* `-c, --config PATH` – path to `configs/global.yaml` (default: `configs/global.yaml`)
* `--catalog PATH` – DuckDB catalog file (default: `data_lake/catalogs/quantedge.duckdb`)
* `--env-file PATH` – env vars file (default: `.env`)
* `--log-level [INFO|DEBUG|WARN|ERROR]` (default: INFO)
* `--dry-run` – compute plan only; no writes
* `--seed INT` – RNG seed for reproducibility
* `--run-id STR` – override auto run id (ties to MLflow)

### 2.2 Commands & subcommands

#### `qedge data`

Data ingestion, validation, joins, and rolls.

* `qedge data ingest [--since YYYY-MM-DD] [--provider tiingo|polygon|fred|alfred|bls|bea] [--universe NAME] [--symbols sym1,sym2] [--timeframe 1min|5min|1h|1d]`

  * **Output:** `data_lake/raw/...` partitions + run manifest (JSON).
* `qedge data validate [--stage raw|bronze|silver] [--table TABLE]`

  * **Output:** validation report (HTML/JSON), exit code non‑zero on failure.
* `qedge data roll-futures [--universe futures] [--rule-set configs/data/futures_roll.yaml]`

  * **Output:** `bronze/continuous/...` with ratio/back‑adjusted + roll calendar table.
* `qedge data build-silver [--market] [--macro] [--mixed] [--asof backward] [--tolerance "≤release_ts"]`

  * **Output:** `silver/...` aligned tables (enforces backward ASOF + release timestamps).

#### `qedge features`

Build feature views.

* `qedge features build [--set market|macro|mixed|all] [--timeframes 1h,1d] [--universe NAME]`

  * **Output:** feature tables in `silver/...` with metadata: feature\_set\_id, content hashes.

#### `qedge mine`

Run miners (SCAMP motifs, spreads, nonlinear screens, diagnostics).

* `qedge mine motif [--windows 20,60,120] [--symbols symA:symB,...] [--detrend none|zscore|hp] [--surrogates N]`

  * **Output:** motif cohorts, forward‑return distributions, surrogate significance; stored under `gold/motif/<edge_id>/...`.
* `qedge mine spreads [--pairs-file PATH|--pairs "X:Y,A:B"] [--lookback N] [--break-test gregory-hansen]`

  * **Output:** cointegration decisions, half‑life, stability stats.
* `qedge mine nonlinear [--pairs-file PATH] [--windows 60,120] [--bootstrap block|wild]`

  * **Output:** dCor/HSIC + time‑series‑valid p‑values.
* `qedge mine diagnostics [--pairs-file PATH] [--scales "2-8w,3-12m"]`

  * **Output:** cross‑wavelet coherence gates with significance masks.

#### `qedge label`

Triple‑barrier labeling & meta‑label scaffolding.

* `qedge label triple-barrier [--edge-id ID] [--vol-horizon 20] [--pt-mult 1.5] [--sl-mult 1.0] [--max-hold Nbars]`

  * **Output:** labels table for the edge, saved to `gold/<edge_id>/labels.parquet`.

#### `qedge validate`

Leakage‑aware evaluation & model selection statistics.

* `qedge validate run [--edge-id ID] [--cv cpcv|rolling] [--folds 6] [--purge Nbars] [--embargo Nbars] [--dsr yes] [--spa yes] [--dm yes]`

  * **Output:** per‑fold metrics, DSR/SPA/DM decisions, MLflow run with artifacts.
* `qedge validate report [--edge-id ID] [--format html|pdf]`

  * **Output:** compiled report with tables/plots under `report_uri`.

#### `qedge registry`

Edge lifecycle management.

* `qedge registry init-edge [--template PATH] --out data_lake/registry/edges/<edge_id>.yaml`
* `qedge registry list [--status any|draft|candidate|bench|oos_verified|canary|live|paused|retired]`
* `qedge registry show --edge-id ID`
* `qedge registry diff --edge-id ID --other-id ID2|--file PATH`
* `qedge registry promote --edge-id ID --to candidate|bench|oos_verified|canary|live`
* `qedge registry pause --edge-id ID [--reason STR]`
* `qedge registry retire --edge-id ID [--reason STR]`
* `qedge registry snapshot [--message STR]`

  * **Output:** signed snapshot (manifest + edge YAML hashes).

#### `qedge paper`

Paper execution loop + reconciliation.

* `qedge paper run [--edges ID1,ID2|--book all-live] [--router ibkr|fcm] [--cadence hourly|eod] [--slippage-model halfspread|impact]`
* `qedge paper reconcile [--date YYYY-MM-DD]`

  * **Output:** fills, IS, slippage attribution; tables under `gold/execution/...`.

#### `qedge fees`

Cost & fee table maintenance.

* `qedge fees refresh [--source ibkr|finra|exchanges]`
* `qedge fees show [--as-of YYYY-MM-DD] [--instrument futures|equity|etf]`

#### `qedge monitor`

Live edge health & degradation checks.

* `qedge monitor run [--edges live] [--rules default|PATH]`

  * **Output:** alerts (stdout + MLflow + optional webhook), auto‑pauses if configured.

---

## 3) Configuration contracts (YAML)

### 3.1 `configs/global.yaml`

```yaml
project:
  name: quantedge
  timezone_default: UTC
  market_timezone: America/New_York
paths:
  lake_root: data_lake
  catalog: data_lake/catalogs/quantedge.duckdb
mlflow:
  tracking_uri: file:./mlruns
  experiment: quantedge-default
runtime:
  orchestrator: prefect
  distributed: ray
  gpu_enabled: false
logging:
  level: INFO
  json: true
  sampling_rate: 1.0
validation_defaults:
  cv: cpcv
  folds: 6
  purge_bars: 20
  embargo_bars: 5
selection_thresholds:
  dsr_min: 0.1
  spa_alpha: 0.05
  dm_alpha: 0.05
costs_profile: default
```

### 3.2 `configs/data/providers.yaml`

```yaml
providers:
  tiingo:
    enabled: true
    base_url: https://api.tiingo.com
    key_env: TIINGO_KEY
    rate_limit_per_min: 60
  polygon:
    enabled: true
    base_url: https://api.polygon.io
    key_env: POLYGON_KEY
    rate_limit_per_min: 300
  fred:
    enabled: true
    base_url: https://api.stlouisfed.org
    key_env: FRED_KEY
  alfred:
    enabled: true
    base_url: https://api.stlouisfed.org
  bls:
    enabled: true
    release_times_et:
      cpi: "08:30:00"
      payrolls: "08:30:00"
  bea:
    enabled: true
    release_times_et:
      gdp: "08:30:00"
      pce: "08:30:00"
```

### 3.3 `configs/data/futures_roll.yaml`

```yaml
rolls:
  ES:
    method: ratio_adjusted
    trigger: volume_lead
    check_time: "16:00:00 America/New_York"
    lag_days: 1
  NQ:
    method: ratio_adjusted
    trigger: volume_lead
    check_time: "16:00:00 America/New_York"
    lag_days: 1
```

### 3.4 `configs/data/symbols.yaml`

```yaml
universes:
  etf_core:
    timeframes: ["1h","1d"]
    symbols: ["SPY","QQQ","IWM","TLT","HYG"]
  futures_micros_exec:  # execution-only routing; discovery uses indices/ES/NQ continuous
    timeframes: ["1h","1d"]
    symbols: ["MES","MNQ","M2K","MYM"]
```

### 3.5 `configs/validation/defaults.yaml`

```yaml
cv:
  scheme: cpcv
  folds: 6
  purge_bars: 20
  embargo_bars: 5
tests:
  dsr: true
  spa: true
  dm: true
metrics:
  primary: sharpe_oos
  secondary: is_shortfall, hit_rate
```

### 3.6 `configs/validation/costs.yaml`

```yaml
profiles:
  default:
    equities:
      broker: ibkr_fixed
      taf: finra_default
      sec31: auto   # module resolves per date (can be 0)
      slippage:
        model: halfspread
        half_spread_bps: 1.0
    futures:
      exchange_fees_table: cme_micro_default
      nfa_fee_per_contract: 0.02
      slippage:
        model: halfspread
        ticks: 1
```

---

## 4) Edge Registry (YAML template & rules)

**Location:** `data_lake/registry/edges/<edge_id>.yaml`
**State machine:** `draft → candidate → bench → oos_verified → canary → live → paused → retired`

### 4.1 Edge YAML template (annotated)

```yaml
edge_id: motif_spy_tlt_20_60
version: "0.1.0"
owner: "charles@company.com"
created_at: "2025-09-07T12:00:00Z"
status: draft

hypothesis: >
  A recurring 20–60 bar drawdown-recovery motif in SPY predicts a 1–3 day mean-reversion
  when TLT concurrently exhibits a volatility compression motif.

universe:
  market_symbols: ["SPY","TLT"]
  timeframes: ["1h","1d"]
  futures_execution: ["MES"]         # execution mapping, not discovery
data_policies:
  asof_join: backward
  release_calendar: configs/data/calendars.yaml
  timezone: America/New_York
  futures_roll_rule: configs/data/futures_roll.yaml

discovery:
  miner: motif
  params:
    windows: [20,60,120]
    detrend: zscore
    surrogate_tests:
      type: iaaft
      n: 200
    gating:
      wavelet_coherence:
        enabled: true
        significance: 0.05
        cone_of_influence: true

features:
  market: ["ret_1","ret_5","rv_20","dd_60","z_20"]
  macro:  []
  mixed:  []

labeling:
  scheme: triple_barrier
  params:
    vol_horizon: 20
    pt_mult: 1.5
    sl_mult: 1.0
    max_hold_bars: 40
  meta_label:
    enabled: false

validation:
  cv_scheme: cpcv
  folds: 6
  purge_bars: 20
  embargo_bars: 5
  tests:
    dsr: {min: 0.1}
    spa: {alpha: 0.05}
    dm:  {alpha: 0.05, baseline: "momentum_20"}

costs:
  profile: default
  snapshot_id: "2025-09-07-default"

promotion_gates:
  min_history_days: 2000
  sharpe_oos_min: 0.6
  is_shortfall_max_bps: 25
  max_drawdown_oos_pct: 12
  dm_win_required: true

risk_limits:
  vol_target: 0.10
  max_gross_exposure: 1.0
  max_positions: 5
  per_trade_risk_bps: 50

artifacts:
  discovery_run: null
  validation_report_uri: null
  gold_table_uri: null
  mlflow_run_id: null

monitoring:
  degrade_on:
    hit_rate_drop_pct: 0.15
    half_life_shift_pct: 0.5
    ks_pvalue_below: 0.01
  action: auto_pause
  cooldown_days: 5

audit:
  data_vintages: []
  catalogs: ["data_lake/catalogs/quantedge.duckdb"]
  container_hash: null
  git_commit: null
```

**Registry rules (enforced by CLI):**

* No `promote canary|live` unless `validation.tests.{dsr,spa,dm}` are present and passed in the last report.
* `gold_table_uri` and `validation_report_uri` are immutable for a given `edge_id@version`.
* Mutations to `status` require a signed registry snapshot to be created.

---

## 5) Data schemas (Parquet table contracts)

*(Types are declarative; the implementation will enforce via Pandera/pyarrow schema.)*

### 5.1 Market bars (`bronze.market_bars`)

* `symbol: str`
* `timeframe: str`  *(e.g., "1h","1d")*
* `ts_utc: timestamp[us]` *(start of bar utc)*
* `open, high, low, close: float64`
* `volume: float64|null`
* `vwap: float64|null`
* `bar_source: str` *("native"|"resampled")*
* **Partitioning:** `symbol`, `timeframe`, `dt=YYYY-MM-DD`

Resampling policy (M17):
- Minute→hourly uses UTC hour buckets with exactly 60 minutes; incomplete hours are skipped (no partial bars).
- Set `bar_source` to `native` for 1min inputs and `resampled` for derived bars; preserve `timeframe` accordingly (e.g., `1h`).

### 5.2 Macro series (`bronze.macro_series`)

* `series_id: str` *(e.g., "CPIAUCSL")*
* `ts_utc: timestamp[us]` *(observation period end)*
* `value: float64`
* `vintage_date: date`
* `asof_ts_utc: timestamp[us]`
* `release_ts_et: time` *(source clock)*
* **Partitioning:** `series_id`, `vintage_date`

### 5.3 ASOF-joined features (`silver.features_market`)

* `symbol, timeframe, ts_utc`
* `ret_1, ret_5, rv_20, dd_60, z_20, ... : float64`
* `feature_set_id: str` *(hash of params + inputs)*
* **Partitioning:** `symbol`, `timeframe`, `dt`

### 5.4 Event features (`silver.features_macro_events`)

* `ts_utc` *(bar timestamp)*, `symbol`, `timeframe`
* `release_name: str` *(CPI, NFP, GDP, PCE)*
* `release_ts_utc: timestamp[us]`
* `delta_std: float64` *(standardized change vs prior vintage)*
* `event_dummy: int8`
* `asof_policy: 'backward'`
* **Partitioning:** `release_name`, `dt`

### 5.5 Labels (`gold.<edge_id>.labels`)

* `symbol, timeframe, ts_utc`
* `label: int8` *(+1, 0, -1)*
* `pt_price, sl_price: float64`
* `exit_ts_utc: timestamp[us]`
* `outcome: str` *("pt","sl","timeout")*

### 5.6 Validation metrics (`gold.<edge_id>.validation`)

* `fold_id: int`, `ts_start`, `ts_end`
* `sharpe_oos: float64`, `dsr: float64`, `spa_p: float64`, `dm_p: float64`
* `is_shortfall_bps: float64`, `hit_rate: float64`, `mcc: float64`
* `cost_profile_id: str`, `slippage_model: str`

---

## 6) Orchestration flows (Prefect names & triggers)

* `flow.data_ingest_nightly` – **when:** end‑of‑day. **writes:** `raw/`
* `flow.macro_events_0831et` – **when:** 08:31 ET. **writes:** `silver/features_macro_events`
* `flow.features_hourly` – **when:** 5 min after bar close. **writes:** `silver/features_market`
* `flow.mine_weekly` – **when:** weekends/off‑hours. **writes:** `gold/<miner>/...`
* `flow.validate_weekly` – **when:** post‑mine. **writes:** `gold/<edge>/validation` + MLflow
* `flow.paper_hourly` – **when:** trading hours. **writes:** `gold/execution/...`
* `flow.monitor_daily` – **when:** EOD. **actions:** auto‑pause edges on breach

*Each flow consumes the same `configs/*` and enriches MLflow with run tags.*

---

## 7) Artifacts & hashing

* **Content hashes:** Blake3 over (sorted rows + schema + config json) per artifact.
* **Feature set ID:** hash of feature params + input table URIs + as‑of policies.
* **Run manifest:** every CLI writes `manifest.json` beside outputs with {run\_id, start/end ts, input URIs, output URIs, git commit, container hash}.

---

## 8) Logging & error policy

* **Format:** one JSON object per line, keys: `ts`, `level`, `logger`, `run_id`, `cmd`, `edge_id`, `message`, `duration_ms`, `exc` (optional).
* **Exit codes:** non‑zero on schema/validation failures, registry rule violations, or missing artifacts for promotions.
* **Retriable errors:** transient provider/network; CLI returns code 75 (temp fail) to hint orchestrator retry.

---

## 9) Security & secrets

* `.env.example` includes all expected keys; actual `.env` not committed.
* CLI refuses to start if a provider is `enabled: true` but its `key_env` is missing.
* Registry mutations (`promote|pause|retire`) require `QEDGE_ALLOW_MUTATIONS=1` in env.

---

## 10) Minimal Make targets (optional, no code)

```text
make init        # create venv, install deps, pre-commit
make build-cpu   # docker build -f docker/base/Dockerfile
make build-gpu   # docker build -f docker/gpu/Dockerfile
make dev-up      # docker compose up tracking stack (MLflow/MinIO, optional)
make lint        # ruff + yamllint
make docs        # build docs (mkdocs/sphinx later)
```

---

## 11) First‑week deliverables (skeleton only)

1. **Repo initialized** with the exact tree above; empty modules contain `README.md` placeholders describing their purpose.
2. **Configs** populated with safe defaults (the YAMLs in §3).
3. **CLI stubs** (argument parsers only) that print the **plan** they would execute and write a `manifest.json` (no data work yet).
4. **DuckDB catalog file** created and empty logical views defined.
5. **MLflow experiment** created and reachable.
6. **Signed registry snapshot** (empty index) created.

---

## 12) Example “happy path” (intended operator flow)

```text
# 1) Pull market + macro data (skeleton prints plan + writes manifest)
qedge -c configs/global.yaml data ingest --provider tiingo --universe etf_core --since 2020-01-01
qedge data ingest --provider alfred
qedge data roll-futures --universe futures_micros_exec

# 2) Build silver (as-of joins enforced)
qedge data build-silver --market --macro --mixed

# 3) Build features
qedge features build --set all --timeframes 1h,1d --universe etf_core

# 4) Initialize an edge from template
qedge registry init-edge --template docs/templates/edge_motif.yaml --out data_lake/registry/edges/motif_spy_tlt_20_60.yaml
qedge registry show --edge-id motif_spy_tlt_20_60

# 5) Run miners + labels + validation
qedge mine motif --windows 20,60,120 --symbols SPY:TLT --surrogates 200
qedge label triple-barrier --edge-id motif_spy_tlt_20_60
qedge validate run --edge-id motif_spy_tlt_20_60 --cv cpcv --folds 6 --dsr yes --spa yes --dm yes
qedge validate report --edge-id motif_spy_tlt_20_60 --format html

# 6) Promotion & paper routing
qedge registry promote --edge-id motif_spy_tlt_20_60 --to canary
qedge paper run --book all-live --router ibkr --cadence hourly
```

---

## 13) Acceptance criteria for the implementation team

* Running any CLI **does not** modify data unless `--dry-run` is omitted; all runs emit a `manifest.json`.
* `qedge data build-silver` refuses to run if any join policy is not **backward ASOF** with a valid release timestamp bound.
* Registry promotions fail with a clear message unless the latest validation report includes passing **DSR**, **SPA**, and **DM** using the cost profile referenced in the edge YAML.
* Every artifact (features, labels, validation results, reports) is saved under a **content‑addressed** path and logged to MLflow with the same hash.

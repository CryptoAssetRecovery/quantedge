# QuantEdge Technical Decisions

## Status & Tracking
- Current snapshot: see `progress.md` (latest update, next steps).
- Milestones and state: `MILESTONES.md` (links to briefs under `docs/milestones/`).
- Decisions index: `DECISIONS.md` with full ADRs under `docs/decisions/`.
- Process & conventions: `AGENTS.md`.

## CLI Quickstart (dev)

- Help (module): `PYTHONPATH=src python -m qedge.cli --help`
- Help (installed): `qedge --help`
- Example: `PYTHONPATH=src python -m qedge.cli mine spreads --pairs X:Y,A:B`
- Subcommand help: `PYTHONPATH=src python -m qedge.cli data ingest --help`
- Bronze validation (golden data): `PYTHONPATH=src python -m qedge.cli data validate-bronze-golden --golden-root tests/data/golden/bronze`
- Silver ASOF validation (golden): `PYTHONPATH=src python -m qedge.cli data validate-silver-asof-golden --golden-root tests/data/golden/bronze --series-id CPI --symbol SPY`
 - Features (golden, minimal materialization): `PYTHONPATH=src QEDGE_IO_PREFER_JSONL=1 python -m qedge.cli features build --set market --universe etf_core --timeframes 1d --materialize --golden-root tests/data/golden/bronze`
- Global options: `--config`, `--catalog`, `--env-file`, `--log-level`, `--dry-run`, `--seed`, `--run-id`
- Notes: current CLI is dry-run only; commands validate options and echo a structured plan.

### Dev environment

1) Create and activate a venv
- `python -m venv .venv && source .venv/bin/activate`

2) Install project (editable) + dev deps
- `pip install -e .[dev]`
- Optional JSON logging: `pip install -e .[logging]` and set `QEDGE_LOG_FORMAT=json`
- Optional validation extras (Pandera+pandas): `pip install -e .[validation]`

3) Run tests
- Single file: `python -m pytest -q tests/unit/test_cli.py` (or `make test`)
- Full suite: `make test-all` (runs `pytest -q`)

### JSON logging (optional)

- Enable JSON output by installing the logging extra and setting `QEDGE_LOG_FORMAT=json`:
  - `pip install -e .[logging]`
  - `QEDGE_LOG_FORMAT=json PYTHONPATH=src python -m qedge.cli --log-level DEBUG data validate`
  - `QEDGE_LOG_FORMAT=json PYTHONPATH=src python -m qedge.cli --log-level DEBUG features build --set market --universe etf_core --timeframes 1d --materialize`
  - Falls back to plain logs if `structlog` is unavailable.

If you see `ModuleNotFoundError: No module named 'typer'`, ensure you're using the same interpreter for pytest as for Python: prefer `python -m pytest` over bare `pytest`, or run `pip install -e .[dev]` inside the active venv.

## Validation & Promotion RUNBOOK (dev)

- Generate labels (from golden fixtures):
  - `PYTHONPATH=src QEDGE_IO_PREFER_JSONL=1 python -m qedge.cli label triple-barrier --edge-id e_demo --golden-root tests/data/golden/bronze --pt-mult 1.0`
- Run validation (CPCV with purge/embargo):
  - `PYTHONPATH=src python -m qedge.cli validate run --edge-id e_demo --folds 6 --purge 20 --embargo 5`
  - Outputs fold metrics under `data_lake/gold/e_demo/validation/fold=*.(parquet|jsonl)`
- Write HTML report:
  - `PYTHONPATH=src python -m qedge.cli validate report --edge-id e_demo --include-plots --emit-json`
  - View `data_lake/gold/e_demo/validation/report.html`
  - Compare against a prior run or file: `PYTHONPATH=src python -m qedge.cli validate report --edge-id e_demo --compare <path/to/report.json|mlflow_run_id>`
- Enforce promotion gates (canary/live require gates):
  - `QEDGE_ALLOW_MUTATIONS=1 PYTHONPATH=src python -m qedge.cli registry promote --edge-id e_demo --to canary`
  - Gates read medians from latest validation: `dsr_prob >= dsr_min`, `spa_p <= spa_alpha`, `dm_p <= dm_alpha` (`configs/global.yaml`)
  - CLI prints a dict with `allowed` and `gating` details (medians, thresholds, reasons).
  - On success, registry edge YAML is updated, an event is appended, and a snapshot is written. When available, the validation report is copied to a content‑addressed store under `data_lake/registry/artifacts/validation_reports/` and recorded as `artifacts.validation_report_uri`.

## 1) High‑level system

**Objective:** Continuously mine relationships across market (OHLC) and macro/time‑stamped datasets, validate them with time‑series‑correct statistics, promote robust “edges” into a live paper‑trading book, and monitor for degradation.

**Key principles**

* **As‑of correctness first:** every feature knows *what was known when* (vintages + release timestamps + backward ASOF joins).
* **Edge lifecycle:** draft → candidate → bench → OOS‑verified → canary → live → paused/retired.
* **Reproducibility:** every artifact (data slice, feature view, CV split, stats) is addressable by content hash + config hash.
* **Friction‑aware:** costs/slippage/reg‑fees embedded at evaluation time, not tacked on later.

---

## 2) Repo layout (monorepo)

```
quantedge/
  README.md
  LICENCE
  pyproject.toml          # env + lock handled by uv/poetry; CUDA optional extras
  .env.example            # API keys (Tiingo/Polygon/FRED) placeholders
  docker/
    base/                 # CPU image
    gpu/                  # CUDA image (SCAMP, CuPy)
  infra/
    compose/              # docker-compose for local stack (MLflow, Prometheus, Grafana)
    k8s/                  # optional manifests for cluster mode
  configs/
    global.yaml           # global toggles: timezone policy, CV defaults, costs
    data/                 # providers, symbols, roll rules, calendars
    schedules/            # Prefect/Dagster schedules: nightly, hourly, 8:30 ET runs
    validation/           # DSR/SPA/DM thresholds, embargo lengths
  data_lake/
    raw/                  # write-once raw pulls, partitioned by provider/symbol/date
    bronze/               # cleaned + typed series (no joins)
    silver/               # feature-ready series (ASOF-joined, vintage-safe)
    gold/                 # modeling tables per edge/version
    registry/             # edge definitions + status snapshots
    catalogs/             # DuckDB catalogs and views
  src/
    qedge/
      cli/                # Typer/Click commands: ingest, build, mine, validate, promote, run
      utils/              # timezones, hashing, file IO, idempotence, retries
      logging/            # structlog/OpenTelemetry setup
      catalog/            # DuckDB/Polars views over the lake, table registry
      data/
        providers/        # Tiingo, Polygon, FRED/ALFRED, BLS, BEA, (Databento optional)
        transforms/       # resampling, OHLCV validators, roll construction for futures
        joins/            # ASOF joins (backward), release timestamp logic
        quality/          # schema checks (Pandera), great-expectations optional
      features/
        market/           # returns, vol, drawdowns, z-scores, rolling stats
        macro/            # yoy, 3m annualized, standardized deltas, event flags
        mixed/            # MIDAS/U-MIDAS feature builders
      miners/
        motif/            # SCAMP/STUMPY pipelines & cohort summarizers
        spreads/          # ADF/Johansen + Gregory–Hansen, half-life, stability
        nonlinear/        # dCor/HSIC w/ time-series-valid p-values
        diagnostics/      # wavelet coherence gate with significance/COI
      labeling/
        triple_barrier/   # barrier calibration per symbol/regime; meta-label hooks
      validation/
        cv/               # purged/embargoed CV, CPCV
        multiple/         # DSR, SPA/Reality Check
        tests/            # DM tests, MCC/Brier, IS/slippage comps
      registry/
        schema/           # Pydantic schemas for edges + promotions
        storage/          # read/write registry; state transitions; audit
        promotion/        # go/no-go logic & rule templates
      execution/
        costs/            # IBKR fees, exchange/NFA, TAF, Section-31 module
        slippage/         # half-spread baseline, Almgren–Chriss IS params
        routers/          # paper adapters (IBKR/FCM), order templates
      reporting/
        build/            # per-edge PDF/HTML reports, fold-by-fold metrics
        monitor/          # live dashboards + degradation rules
  tests/                  # unit + property tests; golden data for joins/labels
  notebooks/              # EDA, one-off investigations (kept read-only in CI)
  docs/                   # architecture, runbooks, style guides
  scripts/                # ops helpers: refresh-fees, reindex-registry, backfill
```

---

## 3) Decisive technology choices (with rationale)

* **Language & core stack:** Python 3.11+; Polars + DuckDB over Parquet.
  *Why:* columnar speed, vectorized ops, file‑based lake; DuckDB gives SQL and persistent catalogs without heavyweight infra.

* **Orchestration:** **Prefect 2.x** (local agent) for simplicity; upgrade to **Dagster** if you want typed asset lineage in‑repo later.
  *Why:* dead-simple local scheduling, retries, and parameterized runs.

* **Distributed compute:** **Ray** for embarrassingly parallel scans/CV & GPU task routing.
  *Why:* easy task/actor model; plays well with Python and GPUs; avoids Dask’s dataframe constraints.

* **GPU kernels:** **SCAMP** for Matrix Profile (GPU/CPU); CuPy where helpful.
  *Why:* best‑in‑class performance for motif discovery; drop to STUMPY for dev/inspection.

* **Experiment tracking & artifacts:** **MLflow** (open-source) + content‑addressed artifacts in `/data_lake/gold` and `/registry`.
  *Why:* searchability + reproducible URIs; no paid SaaS.

* **Data validation:** **Pandera** for DataFrame schema checks (optionally Great Expectations for declarative checks on bronze/silver).
  *Why:* lightweight, Python-native.

* **Config management:** Plain YAML + Pydantic validation (no Hydra).
  *Why:* fewer moving parts; registry is already YAML-heavy.

* **Containers:** Docker with CPU & CUDA variants; NVIDIA runtime for GPU nodes.
  *Why:* reproducible build + isolation.

* **Logging & metrics:** structlog JSON logs; Prometheus + Grafana for runtime metrics; MLflow for model/run metrics.
  *Why:* simple, observable, grep‑friendly.

* **Secrets:** `.env` for local; pluggable provider for Vault/SSM later.
  *Why:* small-footprint, keeps keys out of code.

---

## 4) Data architecture (lake + catalogs)

### 4.1 Partitioning & naming

* **Path schema (raw/bronze):** `provider=…/asset_class=…/symbol=…/date=YYYY-MM-DD/part-*.parquet`
* **Path schema (silver/gold):** `domain=market|macro|mixed/table=…/symbol=…/timeframe=…/dt=YYYY-MM-DD/part-*.parquet`
* **Timezones:** store **UTC** `ts`; carry original exchange tz as metadata; `release_ts_eastern` stored for macro; always convert to `release_ts_utc`.

### 4.2 Futures continuous series

* **Decision:** **Ratio‑adjusted, volume‑based roll**, roll at session close the day after volume lead flips; store both **back‑adjusted** and **non‑adjusted**.
* Persist `roll_calendar` with per‑symbol roll timestamps & deltas for audit.

### 4.3 Macroeconomic vintages & events

* Pull **ALFRED** series; persist `vintage_date` and `asof_ts` (ingest time).
* Store **official release timestamps** per event (CPI/payrolls/PCE/GDP), standardized to **8:30:00 ET** unless source dictates otherwise.
* **ASOF join policy:** **backward** only; tolerance bounded to `[0, release_ts_utc]`. Never `nearest`.

### 4.4 Derived bars

* Resample minute→hourly/daily with **exchange‑aware session calendars**; no mixing across sessions; persist `bar_source` (native vs. resampled).
* M17 policy: minute→hourly uses complete bars only (60 minutes present) on UTC hour boundaries; partial hours are skipped.

---

## 5) Feature & mining scaffolds

### 5.1 Feature fabric

* **Market:** log returns (1–n horizons), realized vol (Parkinson & close‑to‑close), drawdowns, rolling z‑scores.
* **Macro:** YoY, 3‑m annualized, event‑day standardized delta vs prior vintage; event dummies for release windows.
* **Mixed‑frequency:** **U‑MIDAS & MIDAS** feature builders parameterized by lag spans.

### 5.2 Edge miners (pipelines, not implementations)

* **Motif discovery:**

  * Inputs: symbol sets, window bands (e.g., 20, 60, 120 bars), detrend policy.
  * Steps: SCAMP profile → motif cohort extraction → forward‑return distribution → surrogate test (IAAFT) → shortlist.
* **Spreads:**

  * Inputs: candidate baskets/pairs; lookback windows; break tests.
  * Steps: ADF/EG → Johansen → **Gregory–Hansen** break test → half‑life & parameter stability → z‑score bands recommendation.
* **Nonlinear dependence:**

  * Inputs: pair list, rolling window sizes.
  * Steps: dCor/HSIC statistics → **block/wild bootstrap** p‑values → stability filter across windows.
* **Diagnostics:**

  * Cross‑wavelet coherence with **Monte‑Carlo red‑noise significance** and **cone‑of‑influence** mask; used as **gate/qualifier** only.

---

## 6) Edge registry (source of truth)

**Storage:** YAML files under `data_lake/registry/edges/` + SQLite/DuckDB index for fast queries.

**Status machine:** `draft → candidate → bench → oos_verified → canary → live → paused → retired`

**Required fields (per edge):**

* `edge_id` (slug), `version` (semver), `owner`, `created_at`
* **Hypothesis:** plain‑English description + economic rationale
* **Datasets:** symbols/universe, macro series, timeframes, futures roll rules
* **Discovery config:** miner type + parameters (e.g., motif windows), detrending/normalization
* **Feature set signature:** feature names + params + content hashes of inputs
* **Join policy:** ASOF direction, tolerance, release calendar, timezone
* **Labeling policy:** triple‑barrier widths (vol‑scaled), max holding, meta‑label on/off
* **Validation config:** CV scheme (purge/embargo lengths, folds), multiple‑testing controls (DSR, SPA), metrics
* **Costs/slippage:** fee table snapshot IDs; slippage model & parameters
* **Promotion gates:** thresholds (Sharpe OOS, DSR pass, SPA pass, DM vs baseline), min‑periods, max drawdown
* **Risk limits:** per‑trade risk, gross/net exposure caps, concurrent positions
* **Monitoring:** degradation rules (KS shift, half‑life drift, hit‑rate drop), warmup/cooldown
* **Artifacts:** MLflow run IDs, report URIs, gold table URIs
* **Audit:** data vintages & catalogs used, code commit, container hash

**Registry actions (CLI):** `init-edge`, `promote`, `pause`, `retire`, `snapshot`, `compare` (two versions, diff thresholds/artifacts).

---

## 7) Validation & selection harness

* **Cross‑validation:** Purged/embargoed rolling CV; CPCV for model selection phases.
* **Comparisons:** DM test on forecast errors vs baseline (buy‑hold, momentum); report **MCC/Brier** for classification.
* **Multiple testing:** **Deflated Sharpe Ratio** and **Hansen’s SPA** at selection time.
* **Friction realism:** apply fee/TAF/Section‑31 (calendar‑aware), half‑spread + impact.
* **Outputs:** per‑fold tables; DSR/SPA/DM decisions; IS/slippage attribution; pretty report saved to `report_uri`.

**Decision:** *Only* edges that pass DSR + SPA and beat baselines by DM under frictions can be promoted beyond `bench`.

---

## 8) Execution (paper) integration

* **Routers:**

  * `equities/ETFs → IBKR paper`
  * `futures → FCM paper` (or remain in IBKR sim if convenient)
* **Order templates:** marketable‑limit / limit‑at‑touch; bracket orders wired to barrier levels when possible; otherwise internal monitor exits.
* **Position sizing:** instrument‑level vol targeting, min tick value aware; optional Kelly‑fraction cap.
* **Fee modules:** broker schedule snapshots + **exchange/NFA** (futures), **TAF** (equity sells), **Section‑31** (equities; keep calendar‑aware).
* **Run cadence:** hourly decision loop + 8:30 ET macro hooks; EOD reconciliation.

---

## 9) Orchestration & schedules

**Prefect flows**

* `ingest:nightly` (after market close): raw pulls → bronze
* `macro:events` (08:31:00 ET): release stamps → silver event features
* `features:hourly` (5 min after bar close): update market features
* `mine:weekly` (off‑hours): SCAMP runs, spreads battery, nonlinear scans
* `validate:weekly` (after mine): CV/DSR/SPA/DM, write reports
* `promote:manual` (triggered): flip registry status + seed canary
* `paper:hourly` (on trading hours): build signals → router → paper orders
* `monitor:daily`: degradation checks; auto‑downgrade to `paused` if breached

---

## 10) Observability & ops

* **Metrics:**

  * System: task latency, failure rate, GPU util, memory.
  * Research: edges by status, CV completeness, compute hours per edge.
  * Trading: hit‑rate, avg win/loss, IS, slippage vs half‑spread, reject rates.
* **Dashboards:** Grafana panels by the three categories above.
* **Alerts:** Pager/email on (a) registry inconsistency, (b) data lag (e.g., CPI not ingested by 8:35 ET), (c) edge degradation.

---

## 11) Testing strategy (pre‑code commitments)

* **Golden‑set tests:**

  * ASOF joins around a synthetic macro release (verify no pre‑release leakage).
  * Futures roll: confirm ratio/back‑adjustment removes jumps but preserves returns.
  * Triple‑barrier: ensure label outcomes match bracket logic.
* **Property tests:** stationarity tests on spreads; reproducible folds; CV embargo correctness.
* **Performance tests:** SCAMP throughput on 1 GPU/1 CPU baseline, CV parallelization scale with Ray.

---

## 12) Data/provider decisions (v1)

* **Market OHLC:** Tiingo EOD + Polygon minute (for resampling to hourly).
* **Futures history:** research on **index/E‑mini continuous** for depth; execute with **micros** for sizing.
* **Macro & calendars:** FRED/ALFRED + BLS/BEA (official times).
* **Optional:** Databento later for deeper CME history (ticks), if needed.

---

## 13) Security & compliance (right‑sized)

* API keys: `.env` locally; vault provider pluggable; secrets never in configs/registry.
* Access control: registry mutations gated by git review + CLI sign‑off (owner only).
* Data retention: raw/bronze write‑once; silver/gold versioned with immutable hashes.

---

## 14) Runbooks

* **Daily**

  * 08:25 ET: heartbeat on macro calendars; ensure queue empty.
  * 08:31 ET: macro event run completes; silver updated; alert if late.
  * Hourly: feature refresh → signal eval → paper orders → IS capture.
  * EOD: reconciliation + metrics dump; edge degradation scan.

* **Weekly**

  * Mining + validation flows run off‑hours; new reports posted.
  * Promotion mtg: review registry diffs; gate canary toggles.

* **Monthly**

  * Fee tables/TAF/Section‑31 refresh; futures roll calendars update.

---

## 15) Initial edge pack (to keep scope tight but meaningful)

* **Motif:** cross‑asset regime motifs (SPY↔TLT, NQ↔VVIX proxies) on 20/60/120‑bar windows; IAAFT surrogate check; wavelet gate.
* **Spreads:** sector ETF pairs + index‑sector baskets with **Gregory–Hansen** screening; half‑life ≤ 10 trading days only.
* **Mixed‑freq:** U‑MIDAS filters for “risk‑on/off” conditioned on payrolls/CPI surprises (standardized deltas from vintages).
* **Nonlinear screen:** dCor with block bootstrap to confirm robustness on shortlisted pairs only.

---

## 16) What “done” looks like (non‑negotiable)

* You can `init-edge`, `mine`, `validate`, `promote canary`, and `route paper` without opening a notebook.
* Every live edge has: provenance (data/vintages/joins), CV report, DSR/SPA/DM decisions, cost snapshot, and a degradation playbook.
* Re‑running the same config on the same data reproduces the same artifacts byte‑for‑byte.

---

### Final call on two previously fuzzy areas

* **Orchestrator:** **Prefect** now; keep Dagster on deck if you want typed data‑asset graphs later.
* **Distributed runtime:** **Ray** (single/multi‑node), not Dask, because GPU task placement + actor model map cleanly to miners/CV.

---

If this structure looks right, the next step is to instantiate the repo skeleton and stub the CLI commands and Pydantic schemas (no algorithm code yet). That gives you a runnable shell where mining/validation/reporting can be plugged in incrementally.

from __future__ import annotations

from pathlib import Path
import logging
import typer

from qedge.data.planning import compute_ingest_plan
from qedge.utils.manifest import write_manifest
from datetime import date, datetime, timezone

app = typer.Typer(help="Data ingestion, validation, joins, and rolls")


@app.command("catalog-init")
def catalog_init(
    ctx: typer.Context,
    out: Path = typer.Option(Path("data_lake/catalogs/quantedge.duckdb"), "--out", help="Catalog path"),
):
    """Create an empty DuckDB catalog file and write minimal view definitions (SQL) beside it.

    This does not require DuckDB to be installed; it only prepares files. Applying the SQL
    can be done later via DuckDB CLI or Python if available.
    """
    import logging
    from qedge.catalog.views import minimal_views_sql
    from qedge.utils.manifest import write_manifest
    from datetime import datetime, timezone

    logger = logging.getLogger("qedge.data")
    start_ts = datetime.now(timezone.utc)

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Create an empty catalog file if it does not exist
    if not out.exists():
        out.touch()
    # Write views SQL file next to the catalog
    sql_path = out.with_suffix(".views.sql")
    lake_root = (ctx.obj or {}).get("config_data", {}).get("paths", {}).get("lake_root", "data_lake")
    sql_text = minimal_views_sql(lake_root=lake_root)
    sql_path.write_text(sql_text, encoding="utf-8")

    payload = {
        "action": "data.catalog-init",
        "catalog": str(out),
        "views_sql": str(sql_path),
        "lake_root": lake_root,
        "prepared": True,
    }
    logger.info("Catalog init prepared", extra=payload)

    try:
        end_ts = datetime.now(timezone.utc)
        dur_ms = int((end_ts - start_ts).total_seconds() * 1000)
        write_manifest(
            action="data.catalog-init",
            inputs={"lake_root": lake_root},
            targets=[str(out), str(sql_path)],
            ctx_obj=(ctx.obj or {}),
            start_ts=start_ts.isoformat(),
            end_ts=end_ts.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=[str(out), str(sql_path)],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.catalog-init"})
    typer.echo(payload)

@app.command("ingest")
def ingest(
    ctx: typer.Context,
    since: str | None = typer.Option(None, "--since", help="YYYY-MM-DD start date"),
    provider: str | None = typer.Option(
        None,
        "--provider",
        help="Data provider",
        case_sensitive=False,
    ),
    universe: str | None = typer.Option(None, "--universe", help="Universe name"),
    symbols: str | None = typer.Option(None, "--symbols", help="sym1,sym2"),
    timeframe: str | None = typer.Option(None, "--timeframe", help="1min|5min|1h|1d"),
):
    """Stub: compute and echo planned ingestion, no side effects."""
    logger = logging.getLogger("qedge.data")
    start = datetime.now(timezone.utc)
    allowed_providers = {"tiingo", "polygon", "fred", "alfred", "bls", "bea", None}
    if provider not in allowed_providers:
        raise typer.BadParameter("--provider must be one of tiingo|polygon|fred|alfred|bls|bea")
    allowed_timeframes = {"1min", "5min", "1h", "1d", None}
    if timeframe not in allowed_timeframes:
        raise typer.BadParameter("--timeframe must be one of 1min|5min|1h|1d")
    # Validate --since format if provided
    if since:
        try:
            date.fromisoformat(since)
        except Exception as e:
            raise typer.BadParameter("--since must be YYYY-MM-DD") from e
    plan = compute_ingest_plan(
        ctx_obj=(ctx.obj or {}),
        provider=provider,
        since=since,
        universe=universe,
        symbols=symbols,
        timeframe=timeframe,
    )
    payload = plan.to_dict() | {"dry_run": ctx.obj.get("dry_run", True)}
    logger.info("Plan ingest", extra=payload)
    # Emit a minimal dry-run manifest beside the registry per plan.md §7
    try:
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.ingest",
            inputs={
                "provider": plan.provider,
                "base_url": plan.base_url,
                "since": plan.since,
                "universe": plan.universe,
                "symbols": plan.symbols,
                "timeframe": plan.timeframe,
            },
            targets=[plan.target_root, f"pattern:{plan.partition_pattern}"],
            target_root=plan.target_root,
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            source_uris=[plan.base_url] if plan.base_url else [],
            target_uris=[plan.target_root],
            duration_ms=dur_ms,
        )
    except Exception:
        # Non-fatal during scaffolding
        logger.debug("manifest_write_failed", extra={"action": "data.ingest"})
    # Try MLflow run (optional)
    try:
        from qedge.utils.mlflow_integration import start_run
        _ = start_run(
            ctx.obj or {},
            action="data.ingest",
            tags={"action": "data.ingest", "dry_run": ctx.obj.get("dry_run", True)},
            params={k: v for k, v in payload.items() if k in {"provider", "since", "universe", "timeframe", "estimated_calls", "plan_hash"}},
        )
    except Exception:
        pass
    typer.echo(payload)


@app.command("ingest-run")
def ingest_run(
    ctx: typer.Context,
    since: str | None = typer.Option(None, "--since", help="YYYY-MM-DD start date"),
    provider: str = typer.Option(..., "--provider", help="tiingo|polygon", case_sensitive=False),
    symbols: str | None = typer.Option(None, "--symbols", help="sym1,sym2"),
    universe: str | None = typer.Option(None, "--universe", help="Universe name"),
    timeframe: str = typer.Option(..., "--timeframe", help="1d for tiingo, 1min for polygon"),
    fixtures_dir: Path = typer.Option(Path("tests/data/fixtures"), "--fixtures-dir", help="Offline fixtures root"),
):
    """Execute offline ingestion from recorded fixtures and write partitioned raw outputs.

    Notes:
    - Keeps network fully offline for CI.
    - Writes Parquet when pyarrow is present; otherwise falls back to JSONL.
    - Current scope: tiingo(1d EOD) and polygon(1min) only.
    """
    # Ensure context object is a mapping
    if not isinstance(ctx.obj, dict):
        ctx.obj = {}
    start = datetime.now(timezone.utc)
    prov = (provider or "").lower()
    if prov not in {"tiingo", "polygon"}:
        raise typer.BadParameter("--provider must be tiingo|polygon for ingest-run")
    if prov == "tiingo" and timeframe != "1d":
        raise typer.BadParameter("tiingo ingest-run supports timeframe=1d")
    if prov == "polygon" and timeframe != "1min":
        raise typer.BadParameter("polygon ingest-run supports timeframe=1min")
    # Resolve symbols
    ctx_dict = ctx.obj if isinstance(ctx.obj, dict) else {}
    cfg_data = (ctx_dict or {}).get("config_data") or {}
    resolved: list[str] = []
    if symbols:
        resolved = [s.strip() for s in symbols.split(",") if s.strip()]
    elif universe:
        try:
            import yaml  # type: ignore
            from pathlib import Path as _P
            uni_cfg = yaml.safe_load((_P("configs/data/symbols.yaml")).read_text(encoding="utf-8")) or {}
            u = (uni_cfg.get("universes") or {}).get(universe) or {}
            resolved = list(u.get("symbols") or [])
        except Exception:
            resolved = []
    if not resolved:
        raise typer.BadParameter("Provide --symbols or a known --universe")
    # Determine lake root
    lake_root = (
        cfg_data.get("paths", {}).get("lake_root") if isinstance(cfg_data, dict) else None
    ) or "data_lake"
    raw_root = Path(lake_root) / "raw"

    from qedge.data.providers.base import group_records_by_date
    from qedge.utils.io import write_records_parquet_or_jsonl
    from qedge.utils.manifest import write_manifest
    # Force JSONL for deterministic CI output (no pyarrow dependency)
    import os as _os
    _os.environ.setdefault("QEDGE_IO_PREFER_JSONL", "1")

    written: list[str] = []
    total_records = 0
    for sym in resolved:
        if prov == "tiingo":
            from qedge.data.providers.tiingo import load_eod_fixture_records, filter_since

            recs = load_eod_fixture_records(sym, fixtures_dir=fixtures_dir)
            recs = filter_since(recs, since=since)
        else:
            from qedge.data.providers.polygon import load_minute_fixture_records, filter_since

            recs = load_minute_fixture_records(sym, fixtures_dir=fixtures_dir)
            recs = filter_since(recs, since=since)

        total_records += len(recs)
        for ymd, day_recs in group_records_by_date(recs):
            out_dir = raw_root / f"provider={prov}" / "asset_class=equity" / f"symbol={sym}" / f"timeframe={timeframe}" / f"date={ymd}"
            out_path = out_dir / "part-0000.parquet"
            actual = write_records_parquet_or_jsonl(day_recs, out_path)
            written.append(str(actual))

    end = datetime.now(timezone.utc)
    dur_ms = int((end - start).total_seconds() * 1000)
    try:
        manifests_dir = Path(lake_root) / "registry" / "manifests"
        write_manifest(
            action="data.ingest-run",
            inputs={
                "provider": prov,
                "symbols": resolved,
                "timeframe": timeframe,
                "since": since,
                "fixtures_dir": str(fixtures_dir),
            },
            targets=[str(raw_root)],
            target_root=str(raw_root),
            target_uris=written,
            ctx_obj=ctx_dict,
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            base_dir=manifests_dir,
        )
    except Exception:
        pass
    payload = {
        "action": "data.ingest-run",
        "provider": prov,
        "symbols": resolved,
        "timeframe": timeframe,
        "since": since,
        "written_files": written,
        "records": total_records,
        "lake_root": str(lake_root),
    }
    typer.echo(payload)


@app.command("validate")
def validate(
    ctx: typer.Context,
    stage: str = typer.Option("raw", "--stage", help="raw|bronze|silver"),
    table: str | None = typer.Option(None, "--table", help="Specific table id"),
):
    """Stub: validation planning only; returns non-zero on failure in future."""
    logger = logging.getLogger("qedge.data")
    start = datetime.now(timezone.utc)
    if stage not in {"raw", "bronze", "silver"}:
        raise typer.BadParameter("--stage must be raw|bronze|silver")
    payload = {"action": "validate", "stage": stage, "table": table}
    logger.info("Plan validate", extra=payload)
    # Emit a minimal dry-run manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.validate",
            inputs=payload,
            targets=[],
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=[],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.validate"})
    typer.echo(payload)


@app.command("validate-bronze-golden")
def validate_bronze_golden(
    ctx: typer.Context,
    golden_root: Path = typer.Option(Path("tests/data/golden/bronze"), "--golden-root", help="Root of tiny golden bronze dataset"),
):
    """Validate tiny golden bronze data and report resample summary (dry-run).

    - Loads golden CSV partitions for market_bars minute data
    - Cleans/normalizes and validates (Pandera when available)
    - Resamples minute→hourly using strict policy (complete 60-minute coverage)
    - Emits a structured summary and writes a dry-run manifest
    """
    import logging as _logging
    from datetime import datetime as _dt, timezone as _tz
    from qedge.validation.bronze import validate_market_bars_records
    from qedge.data.transforms.bronze import clean_market_bars, resample_minute_to_hour_strict
    from qedge.utils.io import parse_ts

    logger = _logging.getLogger("qedge.data")
    start = _dt.now(_tz.utc)

    base = golden_root / "market_bars"
    discovered: dict[tuple[str, str], list[dict]] = {}
    if base.exists():
        for sym_dir in base.glob("symbol=*"):
            sym = sym_dir.name.split("=", 1)[1]
            for tf_dir in sym_dir.glob("timeframe=*"):
                tf = tf_dir.name.split("=", 1)[1]
                for dt_dir in tf_dir.glob("dt=*"):
                    for part in dt_dir.glob("part-*.csv"):
                        from qedge.utils.io import read_csv_records
                        rows = read_csv_records(part)
                        for r in rows:
                            r = dict(r)
                            r.setdefault("symbol", sym)
                            r.setdefault("timeframe", tf)
                            if isinstance(r.get("ts_utc"), str):
                                try:
                                    r["ts_utc"] = parse_ts(r["ts_utc"])  # type: ignore
                                except Exception:
                                    pass
                        discovered.setdefault((sym, tf), []).extend(rows)

    payload: dict[str, object] = {
        "action": "data.validate-bronze-golden",
        "golden_root": str(golden_root),
        "symbols_timeframes": [
            {"symbol": s, "timeframe": t, "rows": len(v)} for (s, t), v in sorted(discovered.items())
        ],
        "summary": {},
    }

    total_input = 0
    total_clean = 0
    total_hourly = 0
    total_incomplete_hours = 0
    details: list[dict] = []

    from collections import defaultdict as _dd
    from qedge.data.transforms.bronze import _hour_bucket  # type: ignore

    for (sym, tf), rows in sorted(discovered.items()):
        total_input += len(rows)
        cleaned = clean_market_bars(rows, symbol=sym, timeframe=tf, bar_source="native")
        total_clean += len(cleaned)
        v_clean = validate_market_bars_records(cleaned)
        incomplete = 0
        hourly: list[dict] = []
        v_hour = {"checked": 0, "errors": 0, "notes": [], "backend": "structural"}
        if str(tf).lower() in {"1min", "1m"}:
            # Count incomplete hours only for minute data
            counts: dict[object, int] = _dd(int)
            for r in cleaned:
                counts[_hour_bucket(r["ts_utc"])]+=1  # type: ignore
            incomplete = sum(1 for c in counts.values() if c != 60)
            total_incomplete_hours += incomplete
            hourly = resample_minute_to_hour_strict(cleaned)
            total_hourly += len(hourly)
            v_hour = validate_market_bars_records(hourly)
        details.append(
            {
                "symbol": sym,
                "timeframe": tf,
                "input_rows": len(rows),
                "clean_rows": len(cleaned),
                "incomplete_hours": incomplete,
                "hourly_rows": len(hourly),
                "validate_clean": v_clean,
                "validate_hourly": v_hour,
            }
        )

    payload["summary"] = {
        "input_rows": total_input,
        "clean_rows": total_clean,
        "incomplete_hours": total_incomplete_hours,
        "hourly_rows": total_hourly,
        "details": details,
    }

    logger.info("Validate bronze golden", extra={k: v for k, v in payload.items() if k != "summary"})
    # Emit a dry-run manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = _dt.now(_tz.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.validate-bronze-golden",
            inputs={"golden_root": str(golden_root)},
            targets=[],
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[str(golden_root)],
            target_uris=[],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.validate-bronze-golden"})
    typer.echo(payload)


@app.command("roll-futures")
def roll_futures(
    ctx: typer.Context,
    universe: str = typer.Option("futures", "--universe"),
    rule_set: Path = typer.Option(
        Path("configs/data/futures_roll.yaml"),
        "--rule-set",
        help="Path to roll rules",
    ),
):
    """Stub: plan futures roll construction."""
    logger = logging.getLogger("qedge.data")
    start = datetime.now(timezone.utc)
    payload = {"action": "roll-futures", "universe": universe, "rule_set": str(rule_set)}
    logger.info("Plan futures roll", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.roll-futures",
            inputs=payload,
            targets=[],
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[str(rule_set)],
            target_uris=[],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.roll-futures"})
    typer.echo(payload)


@app.command("build-silver")
def build_silver(
    ctx: typer.Context,
    market: bool = typer.Option(False, "--market"),
    macro: bool = typer.Option(False, "--macro"),
    mixed: bool = typer.Option(False, "--mixed"),
    asof: str = typer.Option("backward", "--asof"),
    tolerance: str = typer.Option("≤release_ts", "--tolerance"),
):
    """Stub: plan silver tables alignment."""
    logger = logging.getLogger("qedge.data")
    start = datetime.now(timezone.utc)
    # Enforce strict backward ASOF per plan.md §13
    if asof.lower() != "backward":
        raise typer.BadParameter("--asof must be 'backward' (strict policy)")
    # Enforce tolerance bound relative to official release timestamp for macro
    if tolerance.strip() != "≤release_ts":
        raise typer.BadParameter("--tolerance must be '≤release_ts' to prevent leakage")
    payload = {
        "action": "build-silver",
        "market": market,
        "macro": macro,
        "mixed": mixed,
        "asof": asof,
        "tolerance": tolerance,
    }
    logger.info("Plan build silver", extra=payload)
    # Emit dry-run manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.build-silver",
            inputs=payload,
            targets=[],
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=[],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.build-silver"})
    typer.echo(payload)



@app.command("plan-silver-flow")
def plan_silver_flow(
    ctx: typer.Context,
    market: bool = typer.Option(False, "--market"),
    macro: bool = typer.Option(False, "--macro"),
    mixed: bool = typer.Option(False, "--mixed"),
    asof: str = typer.Option("backward", "--asof"),
    tolerance: str = typer.Option("≤release_ts", "--tolerance"),
):
    """Execute the minimal Prefect silver planning flow (no side effects)."""
    # Enforce strict policies to match CLI stub behavior
    if asof.lower() != "backward":
        raise typer.BadParameter("--asof must be 'backward' (strict policy)")
    if tolerance.strip() != "≤release_ts":
        raise typer.BadParameter("--tolerance must be '≤release_ts' to prevent leakage")
    try:
        from qedge.flows import silver_build_plan  # type: ignore
        out = silver_build_plan(ctx.obj or {}, market=market, macro=macro, mixed=mixed, asof=asof, tolerance=tolerance)
    except Exception:
        # Fallback to a direct no-op plan payload
        out = {
            "action": "silver.build",
            "market": bool(market),
            "macro": bool(macro),
            "mixed": bool(mixed),
            "asof": asof,
            "tolerance": tolerance,
            "targets_preview": [],
            "targets_preview_ca": [],
            "notes": ["prefect_not_available"],
        }
    typer.echo(out)


@app.command("validate-silver-asof-golden")
def validate_silver_asof_golden(
    ctx: typer.Context,
    golden_root: Path = typer.Option(Path("tests/data/golden/bronze"), "--golden-root", help="Root of tiny golden bronze dataset"),
    series_id: str = typer.Option("CPI", "--series-id", help="Macro series id to use"),
    symbol: str = typer.Option("SPY", "--symbol"),
):
    """Validate leak-safe backward ASOF join on golden data.

    Loads minute bars around a release and a tiny macro series row with an
    08:30 ET release, then verifies:
    - Bars before release do not carry the new macro value
    - Bars after release do
    Emits a structured summary and a dry-run manifest.
    """
    import logging as _logging
    from qedge.utils.io import read_csv_records, parse_ts
    from qedge.data.transforms.bronze import clean_market_bars
    from qedge.data.joins import backward_asof_macro_to_market

    logger = _logging.getLogger("qedge.data")
    start = datetime.now(timezone.utc)

    # Load golden minute bars
    bars: list[dict] = []
    base_bars = golden_root / "market_bars" / f"symbol={symbol}" / "timeframe=1min" / "dt=2025-01-02"
    for part in sorted(base_bars.glob("part-*.csv")):
        rows = read_csv_records(part)
        for r in rows:
            r = dict(r)
            r.setdefault("symbol", symbol)
            r.setdefault("timeframe", "1min")
            if isinstance(r.get("ts_utc"), str):
                r["ts_utc"] = parse_ts(r["ts_utc"])  # type: ignore
            bars.append(r)
    bars_clean = clean_market_bars(bars, symbol=symbol, timeframe="1min", bar_source="native")

    # Load golden macro series
    macros: list[dict] = []
    base_macro = golden_root / "macro_series" / f"series_id={series_id}" / "vintage_date=2025-01-02"
    for part in sorted(base_macro.glob("part-*.csv")):
        rows = read_csv_records(part)
        for r in rows:
            r = dict(r)
            if isinstance(r.get("ts_utc"), str):
                r["ts_utc"] = parse_ts(r["ts_utc"])  # type: ignore
            if isinstance(r.get("asof_ts_utc"), str):
                r["asof_ts_utc"] = parse_ts(r["asof_ts_utc"])  # type: ignore
            macros.append(r)

    joined = backward_asof_macro_to_market(bars_clean, macros)
    # Focus on bars within 13:28–13:32 UTC window for summary
    pre = [r for r in joined if str(r["ts_utc"]).startswith("2025-01-02 13:29:")]
    post = [r for r in joined if str(r["ts_utc"]).startswith("2025-01-02 13:31:")]
    pre_has = sum(1 for r in pre if r.get("macro_value") is not None)
    post_has = sum(1 for r in post if r.get("macro_value") is not None)

    payload = {
        "action": "data.validate-silver-asof-golden",
        "series_id": series_id,
        "symbol": symbol,
        "golden_root": str(golden_root),
        "bars_loaded": len(bars_clean),
        "macro_rows": len(macros),
        "pre_release_window_rows": len(pre),
        "post_release_window_rows": len(post),
        "pre_release_with_macro": pre_has,
        "post_release_with_macro": post_has,
        "policy": {"asof": "backward", "tolerance": "≤release_ts"},
    }
    logger.info("Validate silver ASOF golden", extra=payload)

    try:
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="data.validate-silver-asof-golden",
            inputs={"series_id": series_id, "symbol": symbol},
            targets=[],
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[str(golden_root)],
            target_uris=[],
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "data.validate-silver-asof-golden"})
    typer.echo(payload)

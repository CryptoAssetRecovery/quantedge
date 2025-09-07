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


@app.command("validate")
def validate(
    ctx: typer.Context,
    stage: str = typer.Option("raw", "--stage", help="raw|bronze|silver"),
    table: str | None = typer.Option(None, "--table", help="Specific table id"),
):
    """Stub: validation planning only; returns non-zero on failure in future."""
    logger = logging.getLogger("qedge.data")
    if stage not in {"raw", "bronze", "silver"}:
        raise typer.BadParameter("--stage must be raw|bronze|silver")
    payload = {"action": "validate", "stage": stage, "table": table}
    logger.info("Plan validate", extra=payload)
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
    payload = {"action": "roll-futures", "universe": universe, "rule_set": str(rule_set)}
    logger.info("Plan futures roll", extra=payload)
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

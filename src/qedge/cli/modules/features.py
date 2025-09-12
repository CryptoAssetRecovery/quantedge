from __future__ import annotations

import logging
from pathlib import Path
from datetime import datetime, timezone
import typer

from qedge.features.planning import compute_feature_build_plan
from qedge.features.materialize import materialize_from_golden
from qedge.utils.manifest import write_manifest

app = typer.Typer(help="Feature view builders")


@app.command("build")
def build(
    ctx: typer.Context,
    set: str = typer.Option("all", "--set", help="market|macro|mixed|all"),
    timeframes: str | None = typer.Option(None, "--timeframes", help="e.g., 1h,1d"),
    universe: str | None = typer.Option(None, "--universe"),
    materialize: bool = typer.Option(False, "--materialize", help="Actually compute and write outputs when not --dry-run"),
    golden_root: Path = typer.Option(Path("tests/data/golden/bronze"), "--golden-root", help="Path to tiny golden bronze dataset for M11"),
):
    """Plan feature build (non-invasive)."""
    logger = logging.getLogger("qedge.features")
    if set not in {"market", "macro", "mixed", "all"}:
        raise typer.BadParameter("--set must be one of market|macro|mixed|all")
    start = datetime.now(timezone.utc)
    plan = compute_feature_build_plan(
        ctx_obj=(ctx.obj or {}), set=set, timeframes=timeframes, universe=universe
    )
    payload = plan.to_dict()
    logger.info("Plan feature build", extra=payload)
    # Emit a minimal dry-run manifest for features build
    try:
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="features.build",
            inputs={
                "set": plan.set,
                "features": plan.features,
                "universe": plan.universe,
                "symbols": plan.symbols,
                "timeframes": plan.timeframes,
                "feature_set_id": plan.feature_set_id,
            },
            targets=plan.targets_preview,
            target_root=plan.target_root,
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            source_uris=[],
            target_uris=(plan.targets_preview + (plan.targets_preview_ca or [])),
            duration_ms=dur_ms,
        )
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "features.build"})
    # If requested and not dry-run, perform minimal materialization from golden dataset
    targets_written = []
    if materialize and not (ctx.obj or {}).get("dry_run", False):
        if plan.set not in {"market", "all"}:
            logger.warning("Only market set materialization is supported in M11 scaffold")
        symbols = plan.symbols or []
        tfs = plan.timeframes or []
        try:
            targets_written = materialize_from_golden(
                lake_root=plan.lake_root,
                input_root=golden_root,
                symbols=symbols,
                timeframes=tfs,
                feature_set_id=plan.feature_set_id,
            )
        except Exception as e:
            logger.error("materialize_failed", extra={"error": str(e)})
        try:
            end2 = datetime.now(timezone.utc)
            dur2 = int((end2 - start).total_seconds() * 1000)
            write_manifest(
                action="features.materialize",
                inputs={
                    "set": plan.set,
                    "features": plan.features,
                    "universe": plan.universe,
                    "symbols": plan.symbols,
                    "timeframes": plan.timeframes,
                    "feature_set_id": plan.feature_set_id,
                },
                targets=targets_written,
                target_root=plan.target_root,
                ctx_obj=(ctx.obj or {}),
                start_ts=start.isoformat(),
                end_ts=end2.isoformat(),
                source_uris=[str(golden_root)],
                target_uris=targets_written,
                duration_ms=dur2,
            )
        except Exception:
            logger.debug("manifest_write_failed", extra={"action": "features.materialize"})
    # Try MLflow run (optional)
    try:
        from qedge.utils.mlflow_integration import start_run
        _ = start_run(
            ctx.obj or {},
            action="features.build" if not targets_written else "features.materialize",
            tags={"action": "features.build", "dry_run": ctx.obj.get("dry_run", True), "materialized": bool(targets_written)},
            params={k: v for k, v in payload.items() if k in {"set", "timeframes", "universe", "feature_set_id", "plan_hash"}},
        )
    except Exception:
        pass
    out_payload = dict(payload)
    if targets_written:
        out_payload["targets_written"] = targets_written
    typer.echo(out_payload)


@app.command("plan-flow")
def plan_flow(
    ctx: typer.Context,
    set: str = typer.Option("all", "--set", help="market|macro|mixed|all"),
    timeframes: str | None = typer.Option(None, "--timeframes", help="e.g., 1h,1d"),
    universe: str | None = typer.Option(None, "--universe"),
):
    """Execute the minimal Prefect flow that plans feature builds.

    Emits structured JSON logs when QEDGE_LOG_FORMAT=json and structlog is installed.
    This is a no-op flow (planning only)."""
    try:
        from qedge.flows import features_hourly_plan  # type: ignore
        out = features_hourly_plan(ctx.obj or {}, set=set, timeframes=timeframes, universe=universe)
    except Exception:
        # Fallback to direct planner if flow import fails for any reason
        from qedge.features.planning import compute_feature_build_plan
        plan = compute_feature_build_plan(ctx_obj=(ctx.obj or {}), set=set, timeframes=timeframes, universe=universe)
        out = plan.to_dict()
    typer.echo(out)

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
import typer


app = typer.Typer(help="Leakage-aware evaluation and model selection")


@app.command("run")
def run(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    cv: str = typer.Option("cpcv", "--cv", help="cpcv|rolling"),
    folds: int = typer.Option(6, "--folds"),
    purge: int = typer.Option(20, "--purge"),
    embargo: int = typer.Option(5, "--embargo"),
    dsr_sr0: float = typer.Option(0.0, "--dsr-sr0", help="Sharpe threshold for DSR (PSR)"),
    spa_reps: int = typer.Option(200, "--spa-reps", help="SPA bootstrap repetitions"),
    spa_block: int = typer.Option(8, "--spa-block", help="SPA circular block size"),
    dm_lag: int = typer.Option(-1, "--dm-lag", help="DM Newey–West lag (<=0 for auto)"),
    dsr: bool = typer.Option(True, "--dsr"),
    spa: bool = typer.Option(True, "--spa"),
    dm: bool = typer.Option(True, "--dm"),
):
    logger = logging.getLogger("qedge.validate")
    if cv not in {"cpcv", "rolling"}:
        raise typer.BadParameter("--cv must be cpcv|rolling")
    if folds <= 0 or purge < 0 or embargo < 0:
        raise typer.BadParameter("--folds must be > 0; --purge/--embargo must be >= 0")
    payload = {
        "action": "validate.run",
        "edge_id": edge_id,
        "cv": cv,
        "folds": folds,
        "purge": purge,
        "embargo": embargo,
        "dsr_sr0": dsr_sr0,
        "spa_reps": spa_reps,
        "spa_block": spa_block,
        "dm_lag": dm_lag,
        "dsr": dsr,
        "spa": spa,
        "dm": dm,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan validate run", extra=payload)
    targets: list[str] = []
    is_dry = bool((ctx.obj or {}).get("dry_run", False))
    if not is_dry:
        try:
            lake_root = (ctx.obj or {}).get("paths", {}).get("lake_root", "data_lake")
        except Exception:
            lake_root = "data_lake"
        try:
            from qedge.validation.harness import run_validation
            from qedge.utils.io import read_records_parquet_or_jsonl

            # Optional MLflow context
            mlflow_run_id = None
            try:
                from qedge.utils.mlflow_integration import resolve_settings, ensure_experiment
                import mlflow  # type: ignore

                settings = resolve_settings(ctx.obj)
                mlflow.set_tracking_uri(settings["tracking_uri"])  # type: ignore
                ensure_experiment(mlflow, settings["experiment"])  # type: ignore
                with mlflow.start_run(run_name=str((ctx.obj or {}).get("run_id") or "validate.run")) as run:  # type: ignore
                    mlflow_run_id = str(run.info.run_id)
                    mlflow.set_tags({"action": "validate.run", "edge_id": edge_id, "cv": cv})  # type: ignore
                    mlflow.log_params({"folds": folds, "purge": purge, "embargo": embargo})  # type: ignore
                    res = run_validation(
                        lake_root=lake_root,
                        edge_id=edge_id,
                        cv=cv,
                        folds=folds,
                        purge=purge,
                        embargo=embargo,
                        dsr_sr0=dsr_sr0,
                        spa_reps=spa_reps,
                        spa_block=spa_block,
                        dm_lag=(None if dm_lag <= 0 else dm_lag),
                    )
                    out_dir = res.get("out_dir")
                    targets = list(res.get("written", []) or [])
                    # Aggregate metrics for logging
                    dsr_vals: list[float] = []
                    spa_vals: list[float] = []
                    dm_vals: list[float] = []
                    if out_dir:
                        from pathlib import Path

                        p = Path(str(out_dir))
                        for part in sorted(p.glob("fold=*.*")):
                            recs = read_records_parquet_or_jsonl(part)
                            for r in recs:
                                try:
                                    dsr_vals.append(float(r.get("dsr_prob", 0.0) or 0.0))
                                    spa_vals.append(float(r.get("spa_p", 1.0) or 1.0))
                                    dm_vals.append(float(r.get("dm_p", 1.0) or 1.0))
                                except Exception:
                                    pass
                        try:
                            mlflow.log_artifacts(str(p))  # type: ignore
                        except Exception:
                            pass
                    if dsr_vals:
                        import statistics as _stats

                        mlflow.log_metrics(  # type: ignore
                            {
                                "dsr_prob_median": _stats.median(dsr_vals),
                                "spa_p_median": _stats.median(spa_vals) if spa_vals else 1.0,
                                "dm_p_median": _stats.median(dm_vals) if dm_vals else 1.0,
                            }
                        )
            except Exception:
                # No MLflow; run harness standalone
                res = run_validation(
                    lake_root=lake_root,
                    edge_id=edge_id,
                    cv=cv,
                    folds=folds,
                    purge=purge,
                    embargo=embargo,
                    dsr_sr0=dsr_sr0,
                    spa_reps=spa_reps,
                    spa_block=spa_block,
                    dm_lag=(None if dm_lag <= 0 else dm_lag),
                )
                targets = list(res.get("written", []) or [])
            logger.info("validate_run_complete", extra={"written": len(targets)})
        except Exception as e:
            logger.error("validate_run_failed", extra={"error": str(e)})
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="validate.run", inputs=payload, targets=targets, ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=targets)
    except Exception:
        logging.getLogger("qedge.validate").debug("manifest_write_failed", extra={"action": "validate.run"})
    out = dict(payload)
    if targets:
        out["targets_written"] = targets
    typer.echo(out)


@app.command("report")
def report(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    format: str = typer.Option("html", "--format", help="html|pdf"),
    include_plots: bool = typer.Option(True, "--include-plots/--no-plots", help="Embed inline PNG visuals"),
    emit_json: bool = typer.Option(True, "--emit-json/--no-json", help="Write report.json alongside HTML"),
    compare: str | None = typer.Option(None, "--compare", help="Path to report.json or MLflow run_id to compare against"),
):
    logger = logging.getLogger("qedge.validate")
    if format not in {"html", "pdf"}:
        raise typer.BadParameter("--format must be html|pdf")
    payload = {"action": "validate.report", "edge_id": edge_id, "format": format}
    logger.info("Plan validate report", extra=payload)
    targets: list[str] = []
    try:
        lake_root = (ctx.obj or {}).get("paths", {}).get("lake_root", "data_lake")
    except Exception:
        lake_root = "data_lake"
    # Only HTML is implemented; PDF is a future enhancement
    if format == "html":
        try:
            from qedge.validation.report import write_html_report, write_json_report
            
            out_dir = Path(lake_root) / "gold" / edge_id / "validation"
            # Resolve thresholds from config
            cfg = (ctx.obj or {}).get("config_data") or {}
            sel = (cfg.get("selection_thresholds") or {}) if isinstance(cfg, dict) else {}
            thresholds = {
                "dsr_min": float(sel.get("dsr_min", 0.1) or 0.1),
                "spa_alpha": float(sel.get("spa_alpha", 0.05) or 0.05),
                "dm_alpha": float(sel.get("dm_alpha", 0.05) or 0.05),
            }
            baseline_medians = None
            baseline_meta: dict | None = None
            # Optional comparison target
            if compare:
                comp_path = Path(compare)
                if comp_path.exists():
                    # Read medians from local report.json
                    try:
                        import json as _json
                        obj = _json.loads(comp_path.read_text(encoding="utf-8"))
                        if isinstance(obj, dict):
                            med = obj.get("medians")
                            if isinstance(med, dict):
                                baseline_medians = {k: float(v) for k, v in med.items() if isinstance(v, (int, float))}
                                baseline_meta = {"source": "file", "path": str(comp_path)}
                    except Exception:
                        pass
                else:
                    # Treat as MLflow run id and attempt to fetch report.json artifact
                    try:
                        from qedge.utils.mlflow_integration import resolve_settings
                        mlflow = __import__("mlflow")  # type: ignore
                        settings = resolve_settings(ctx.obj)
                        mlflow.set_tracking_uri(settings["tracking_uri"])  # type: ignore
                        from mlflow.tracking import MlflowClient  # type: ignore
                        client = MlflowClient()
                        import tempfile, os
                        with tempfile.TemporaryDirectory() as tmpd:
                            local = client.download_artifacts(compare, "report.json", tmpd)  # type: ignore
                            try:
                                import json as _json
                                obj = _json.loads(Path(local).read_text(encoding="utf-8"))
                                if isinstance(obj, dict):
                                    med = obj.get("medians")
                                    if isinstance(med, dict):
                                        baseline_medians = {k: float(v) for k, v in med.items() if isinstance(v, (int, float))}
                                        baseline_meta = {"source": "mlflow_run", "run_id": compare}
                            except Exception:
                                pass
                    except Exception:
                        # ignore MLflow failures; no comparison will be shown
                        pass
            # Optionally write JSON summary
            json_path = None
            if emit_json:
                json_path = write_json_report(out_dir, edge_id=edge_id, thresholds=thresholds, baseline_medians=baseline_medians, baseline_meta=baseline_meta)
                targets.append(str(json_path))
            # Then write HTML with optional visuals and gate overlay
            report_path = write_html_report(
                out_dir,
                title=f"Validation Report — {edge_id}",
                thresholds=thresholds,
                edge_id=edge_id,
                include_plots=include_plots,
                baseline_medians=baseline_medians,
                baseline_meta=baseline_meta,
            )
            targets.append(report_path)
            extra = {"html": report_path}
            if json_path:
                extra["json"] = json_path
            logger.info("validate_report_written", extra=extra)
            # Log artifacts to MLflow when available
            try:
                from qedge.utils.mlflow_integration import start_run
                run_id = start_run(ctx.obj, "validate.report", tags={"action": "validate.report", "edge_id": edge_id}, params={"include_plots": include_plots, "emit_json": emit_json})
                if run_id:
                    import mlflow  # type: ignore
                    mlflow.log_artifacts(str(out_dir))  # type: ignore
            except Exception:
                pass
        except Exception as e:
            logger.error("validate_report_failed", extra={"error": str(e)})
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="validate.report", inputs=payload, targets=targets, ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=targets)
    except Exception:
        logging.getLogger("qedge.validate").debug("manifest_write_failed", extra={"action": "validate.report"})
    out = dict(payload)
    if targets:
        out["targets_written"] = targets
    typer.echo(out)

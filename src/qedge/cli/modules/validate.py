from __future__ import annotations

import logging
from datetime import datetime, timezone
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
        "dsr": dsr,
        "spa": spa,
        "dm": dm,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan validate run", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="validate.run", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.validate").debug("manifest_write_failed", extra={"action": "validate.run"})
    typer.echo(payload)


@app.command("report")
def report(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    format: str = typer.Option("html", "--format", help="html|pdf"),
):
    logger = logging.getLogger("qedge.validate")
    if format not in {"html", "pdf"}:
        raise typer.BadParameter("--format must be html|pdf")
    payload = {"action": "validate.report", "edge_id": edge_id, "format": format}
    logger.info("Plan validate report", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="validate.report", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.validate").debug("manifest_write_failed", extra={"action": "validate.report"})
    typer.echo(payload)

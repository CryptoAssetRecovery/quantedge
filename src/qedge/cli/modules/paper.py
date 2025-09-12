from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Paper execution and reconciliation")


@app.command("run")
def run(
    ctx: typer.Context,
    edges: str | None = typer.Option(None, "--edges"),
    book: str | None = typer.Option(None, "--book"),
    router: str = typer.Option("ibkr", "--router", help="ibkr|fcm"),
    cadence: str = typer.Option("eod", "--cadence", help="hourly|eod"),
    slippage_model: str = typer.Option("halfspread", "--slippage-model"),
):
    logger = logging.getLogger("qedge.paper")
    if router not in {"ibkr", "fcm"}:
        raise typer.BadParameter("--router must be ibkr|fcm")
    if cadence not in {"hourly", "eod"}:
        raise typer.BadParameter("--cadence must be hourly|eod")
    if slippage_model not in {"halfspread", "impact"}:
        raise typer.BadParameter("--slippage-model must be halfspread|impact")
    payload = {
        "action": "paper.run",
        "edges": edges,
        "book": book,
        "router": router,
        "cadence": cadence,
        "slippage_model": slippage_model,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan paper run", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="paper.run", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.paper").debug("manifest_write_failed", extra={"action": "paper.run"})
    typer.echo(payload)


@app.command("reconcile")
def reconcile(
    ctx: typer.Context,
    date: str | None = typer.Option(None, "--date", help="YYYY-MM-DD"),
):
    logger = logging.getLogger("qedge.paper")
    payload = {"action": "paper.reconcile", "date": date}
    logger.info("Plan paper reconcile", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="paper.reconcile", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.paper").debug("manifest_write_failed", extra={"action": "paper.reconcile"})
    typer.echo(payload)

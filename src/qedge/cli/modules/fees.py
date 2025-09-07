from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Cost and fee table maintenance")


@app.command("refresh")
def refresh(
    ctx: typer.Context,
    source: str = typer.Option("ibkr", "--source", help="ibkr|finra|exchanges"),
):
    logger = logging.getLogger("qedge.fees")
    if source not in {"ibkr", "finra", "exchanges"}:
        raise typer.BadParameter("--source must be ibkr|finra|exchanges")
    payload = {"action": "fees.refresh", "source": source}
    start = datetime.now(timezone.utc)
    logger.info("Plan fees refresh", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="fees.refresh", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.fees").debug("manifest_write_failed", extra={"action": "fees.refresh"})
    typer.echo(payload)


@app.command("show")
def show(
    ctx: typer.Context,
    as_of: str | None = typer.Option(None, "--as-of"),
    instrument: str | None = typer.Option(None, "--instrument", help="futures|equity|etf"),
):
    logger = logging.getLogger("qedge.fees")
    if instrument and instrument not in {"futures", "equity", "etf"}:
        raise typer.BadParameter("--instrument must be futures|equity|etf")
    payload = {"action": "fees.show", "as_of": as_of, "instrument": instrument}
    logger.info("Plan fees show", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="fees.refresh", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.fees").debug("manifest_write_failed", extra={"action": "fees.refresh"})
    typer.echo(payload)

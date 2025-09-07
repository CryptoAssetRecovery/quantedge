from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Live edge health monitoring")


@app.command("run")
def run(
    ctx: typer.Context,
    edges: str = typer.Option("live", "--edges"),
    rules: str = typer.Option("default", "--rules"),
):
    logger = logging.getLogger("qedge.monitor")
    payload = {"action": "monitor.run", "edges": edges, "rules": rules}
    start = datetime.now(timezone.utc)
    logger.info("Plan monitor run", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="monitor.run", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.monitor").debug("manifest_write_failed", extra={"action": "monitor.run"})
    typer.echo(payload)

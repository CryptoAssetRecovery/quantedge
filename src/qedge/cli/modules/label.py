from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Labeling: triple-barrier and meta-label scaffolding")


@app.command("triple-barrier")
def triple_barrier(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    vol_horizon: int = typer.Option(20, "--vol-horizon"),
    pt_mult: float = typer.Option(1.5, "--pt-mult"),
    sl_mult: float = typer.Option(1.0, "--sl-mult"),
    max_hold: int = typer.Option(40, "--max-hold"),
):
    logger = logging.getLogger("qedge.label")
    if vol_horizon <= 0:
        raise typer.BadParameter("--vol-horizon must be > 0")
    if pt_mult <= 0 or sl_mult <= 0:
        raise typer.BadParameter("--pt-mult and --sl-mult must be > 0")
    if max_hold <= 0:
        raise typer.BadParameter("--max-hold must be > 0")
    payload = {
        "action": "label.triple-barrier",
        "edge_id": edge_id,
        "vol_horizon": vol_horizon,
        "pt_mult": pt_mult,
        "sl_mult": sl_mult,
        "max_hold": max_hold,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan triple-barrier", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="label.triple-barrier", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.label").debug("manifest_write_failed", extra={"action": "label.triple-barrier"})
    typer.echo(payload)

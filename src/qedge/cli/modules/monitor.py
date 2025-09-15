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
    # Execute if not dry-run
    ctx_obj = (ctx.obj or {})
    dry_run = bool(ctx_obj.get("dry_run", False))
    result: dict | None = None
    try:
        if not dry_run:
            from qedge.reporting.monitor.run import run_monitor as _run

            result = _run(ctx_obj=ctx_obj, edges=edges, rules=rules)
            payload["result"] = {
                "edges": result.get("edges", []),
                "decisions": result.get("decisions", []),
                "actions": result.get("actions", []),
            }
    except Exception as e:
        payload["error"] = str(e)
        logger.debug("monitor_run_failed", extra={"error": str(e)})
    # Manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="monitor.run",
            inputs=payload,
            targets=[],
            ctx_obj=ctx_obj,
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=[],
        )
    except Exception:
        logging.getLogger("qedge.monitor").debug("manifest_write_failed", extra={"action": "monitor.run"})
    typer.echo(payload)

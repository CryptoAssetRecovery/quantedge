from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Edge lifecycle management")


@app.command("init-edge")
def init_edge(
    ctx: typer.Context,
    template: str | None = typer.Option(None, "--template"),
    out: str = typer.Option(..., "--out"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.init-edge", "template": template, "out": out}
    start = datetime.now(timezone.utc)
    logger.info("Plan registry init-edge", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.list", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("list")
def list_edges(
    ctx: typer.Context,
    status: str = typer.Option("any", "--status"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.list", "status": status}
    logger.info("Plan registry list", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.show", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("show")
def show(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.show", "edge_id": edge_id}
    logger.info("Plan registry show", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.diff", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("diff")
def diff(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    other_id: str | None = typer.Option(None, "--other-id"),
    file: str | None = typer.Option(None, "--file"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {
        "action": "registry.diff",
        "edge_id": edge_id,
        "other_id": other_id,
        "file": file,
    }
    logger.info("Plan registry diff", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.promote", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("promote")
def promote(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    to: str = typer.Option(..., "--to"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.promote", "edge_id": edge_id, "to": to}
    logger.info("Plan registry promote", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.pause", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("pause")
def pause(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    reason: str | None = typer.Option(None, "--reason"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.pause", "edge_id": edge_id, "reason": reason}
    logger.info("Plan registry pause", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.retire", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("retire")
def retire(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    reason: str | None = typer.Option(None, "--reason"),
):
    logger = logging.getLogger("qedge.registry")
    payload = {"action": "registry.retire", "edge_id": edge_id, "reason": reason}
    logger.info("Plan registry retire", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.init-edge", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.init-edge"})
    typer.echo(payload)


@app.command("snapshot")
def snapshot(
    ctx: typer.Context,
    message: str | None = typer.Option(None, "--message"),
):
    logger = logging.getLogger("qedge.registry")
    start = datetime.now(timezone.utc)
    try:
        from qedge.registry.snapshot import create_snapshot
        snap = create_snapshot(ctx.obj or {}, message)
    except Exception as e:
        snap = {"error": str(e)}
    payload = {"action": "registry.snapshot", "message": message, **snap}
    safe = {k: v for k, v in payload.items() if k not in {"edges", "message"}}
    logger.info("Registry snapshot created", extra=safe)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.snapshot", inputs={"message": message}, targets=[payload.get("snapshot_path", "")], ctx_obj=(ctx.obj or {}), start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms, source_uris=[], target_uris=[payload.get("snapshot_path", "")])
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "registry.snapshot"})
    typer.echo(payload)

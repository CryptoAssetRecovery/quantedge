from __future__ import annotations

import logging
from datetime import datetime, timezone
import os
from pathlib import Path
import typer


app = typer.Typer(help="Edge lifecycle management")


@app.command("init-edge")
def init_edge(
    ctx: typer.Context,
    template: str | None = typer.Option(None, "--template"),
    out: str = typer.Option(..., "--out"),
):
    logger = logging.getLogger("qedge.registry")
    # Resolve output path relative to configured lake_root if a bare name is passed
    cfg = (ctx.obj or {}).get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
    out_path = Path(out)
    if not out_path.is_absolute():
        out_path = Path(out)
    payload = {"action": "registry.init-edge", "template": template, "out": str(out_path)}
    start = datetime.now(timezone.utc)
    logger.info("Plan registry init-edge", extra=payload)
    transition_invalid = False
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


@app.command("list")
def list_edges(
    ctx: typer.Context,
    status: str = typer.Option("any", "--status"),
):
    logger = logging.getLogger("qedge.registry")
    # Discover edges under lake_root/registry/edges
    cfg = (ctx.obj or {}).get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
    edges_dir = Path(lake_root) / "registry" / "edges"
    items: list[dict] = []
    try:
        for p in sorted(edges_dir.glob("*.yaml")):
            items.append({"edge_path": str(p), "exists": True})
    except Exception:
        pass
    payload = {"action": "registry.list", "status": status, "edges_dir": str(edges_dir), "count": len(items), "items": items}
    logger.info("Plan registry list", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.list", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.list"})
    typer.echo(payload)


@app.command("show")
def show(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
):
    logger = logging.getLogger("qedge.registry")
    # Resolve the edge path under the lake
    cfg = (ctx.obj or {}).get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
    edge_path = Path(lake_root) / "registry" / "edges" / f"{edge_id}.yaml"
    edge_obj = None
    exists = edge_path.exists()
    if exists:
        try:
            from qedge.registry.schema import load_edge  # lazy import
            model = load_edge(edge_path)
            # Convert to dict for echo; handle model vs dict
            edge_obj = model.model_dump() if hasattr(model, "model_dump") else (model if isinstance(model, dict) else {})
        except Exception as e:
            edge_obj = {"error": str(e)}
    payload = {"action": "registry.show", "edge_id": edge_id, "edge_path": str(edge_path), "exists": exists, "edge": edge_obj}
    logger.info("Plan registry show", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.show", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.show"})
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
    # Attempt to load both sides using schema loader if available
    cfg = (ctx.obj or {}).get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
    left_path = Path(lake_root) / "registry" / "edges" / f"{edge_id}.yaml"
    right_path = Path(file) if file else (Path(lake_root) / "registry" / "edges" / f"{other_id}.yaml" if other_id else None)
    try:
        from qedge.registry.schema import load_edge  # lazy import
        left = load_edge(left_path) if left_path.exists() else {"exists": False, "edge_path": str(left_path)}
        right = load_edge(right_path) if (right_path and right_path.exists()) else {"exists": False, "edge_path": (str(right_path) if right_path else None)}
        # Only include surface-level keys for now
        payload["left"] = left.model_dump() if hasattr(left, "model_dump") else left
        payload["right"] = right.model_dump() if hasattr(right, "model_dump") else right
    except Exception:
        # Keep payload minimal if loader not available
        payload["left"] = {"edge_path": str(left_path)}
        payload["right"] = {"edge_path": (str(right_path) if right_path else None)}
    logger.info("Plan registry diff", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.diff", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.diff"})
    typer.echo(payload)


@app.command("promote")
def promote(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    to: str = typer.Option(..., "--to"),
):
    logger = logging.getLogger("qedge.registry")
    valid_targets = {"candidate", "bench", "oos_verified", "canary", "live"}
    # Gather thresholds from config and evaluate gates using helper
    cfg = (ctx.obj or {}).get("config_data") or {}
    gating_info = None
    meets_gates = True
    try:
        if to in {"canary", "live"}:
            from qedge.registry.enforcement import evaluate_validation_gates  # type: ignore

            gr = evaluate_validation_gates(edge_id, cfg)
            meets_gates = gr.meets_gates
            gating_info = {
                "dsr_prob_median": gr.dsr_prob_median,
                "spa_p_median": gr.spa_p_median,
                "dm_p_median": gr.dm_p_median,
                "thresholds": gr.thresholds,
            }
            if gr.reason:
                gating_info["reason"] = gr.reason
    except Exception as e:
        meets_gates = False
        gating_info = {"reason": f"gating_eval_error:{e}"}

    # Transition validation (advisory unless edge YAML exists)
    current_status = None
    try:
        import yaml as _yaml  # type: ignore

        lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
        edge_path = Path(lake_root) / "registry" / "edges" / f"{edge_id}.yaml"
        if edge_path.exists():
            data = _yaml.safe_load(edge_path.read_text(encoding="utf-8")) or {}
            if isinstance(data, dict):
                current_status = data.get("status")
        if current_status is not None:
            from qedge.registry.enforcement import validate_transition  # type: ignore

            ok, reason = validate_transition(current_status, to)
            if not ok:
                meets_gates = False if to in {"canary", "live"} else meets_gates
                # Mark disallowed; will be reflected below in allowed/note
                gating_info = (gating_info or {})
                gating_info["reason"] = (gating_info.get("reason") + "," if gating_info.get("reason") else "") + (reason or "invalid_transition")
                transition_invalid = True
            else:
                transition_invalid = False
        else:
            transition_invalid = False
    except Exception:
        transition_invalid = False

    allowed = to in valid_targets and (os.getenv("QEDGE_ALLOW_MUTATIONS") == "1") and (meets_gates or to not in {"canary", "live"}) and (not transition_invalid)
    note = None
    if to not in valid_targets:
        note = "invalid target"
    elif os.getenv("QEDGE_ALLOW_MUTATIONS") != "1":
        note = "mutations disabled (env not set)"
    elif to in {"canary", "live"} and not meets_gates:
        note = "validation_gates_not_met"
    elif transition_invalid:
        note = "invalid transition"
    payload = {"action": "registry.promote", "edge_id": edge_id, "to": to, "allowed": allowed, "note": note}
    if gating_info is not None:
        payload["gating"] = gating_info
    logger.info("Plan registry promote", extra=payload)
    # If allowed, perform writebacks and snapshot
    if allowed:
        try:
            cfg = (ctx.obj or {}).get("config_data") or {}
            lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
            from qedge.registry.storage.writeback import (
                set_status as _set_status,
                set_validation_report_uri as _set_report_uri,
                materialize_content_addressed_copy as _ca_copy,
                is_content_addressed_uri as _is_ca,
            )
            # Try to capture validation report URI for traceability
            val_dir = Path(lake_root) / "gold" / edge_id / "validation"
            report_uri = None
            rj = val_dir / "report.json"
            rh = val_dir / "report.html"
            if rj.exists():
                # Materialize content-addressed copy under registry/artifacts
                try:
                    report_uri = _ca_copy(lake_root, src_path=rj, family="validation_reports", leaf_name="report.json")
                except Exception:
                    report_uri = rj.as_posix()
            elif rh.exists():
                try:
                    report_uri = _ca_copy(lake_root, src_path=rh, family="validation_reports", leaf_name="report.html")
                except Exception:
                    report_uri = rh.as_posix()
            set_report_res = None
            if report_uri:
                # Require CA only for canary/live; best-effort otherwise
                req_ca = to in {"canary", "live"}
                set_report_res = _set_report_uri(lake_root, edge_id=edge_id, uri=report_uri, require_content_addressed=req_ca)
                if req_ca and set_report_res and set_report_res.get("status") == "rejected":
                    # Block promotion if we couldn't satisfy CA requirement
                    payload["allowed"] = False
                    payload["note"] = "report_uri_not_content_addressed"
                    typer.echo(payload)
                    return
            # Write status and append an event
            info = {"report_uri": report_uri}
            if gating_info:
                info.update({
                    "dsr_prob_median": gating_info.get("dsr_prob_median"),
                    "spa_p_median": gating_info.get("spa_p_median"),
                    "dm_p_median": gating_info.get("dm_p_median"),
                    "thresholds": gating_info.get("thresholds"),
                })
            wb = _set_status(lake_root, edge_id=edge_id, to_status=to, reason=note, info=info)
            payload["writeback"] = {"status": wb, "report": set_report_res}
            # Snapshot emission
            try:
                from qedge.registry.snapshot import create_snapshot

                snap = create_snapshot(ctx.obj or {}, message=f"promote {edge_id} to {to}")
                payload["snapshot"] = {k: v for k, v in snap.items() if k != "edges"}
            except Exception as e:
                payload["snapshot_error"] = str(e)
        except Exception as e:
            payload["write_error"] = str(e)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.promote", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.promote"})
    typer.echo(payload)


@app.command("pause")
def pause(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    reason: str | None = typer.Option(None, "--reason"),
):
    logger = logging.getLogger("qedge.registry")
    allowed = os.getenv("QEDGE_ALLOW_MUTATIONS") == "1"
    note = None if allowed else "mutations disabled (env not set)"
    payload = {"action": "registry.pause", "edge_id": edge_id, "reason": reason, "allowed": allowed, "note": note}
    logger.info("Plan registry pause", extra=payload)
    if allowed:
        try:
            cfg = (ctx.obj or {}).get("config_data") or {}
            lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
            from qedge.registry.storage.writeback import set_status as _set_status

            wb = _set_status(lake_root, edge_id=edge_id, to_status="paused", reason=reason, info=None)
            payload["writeback"] = wb
            try:
                from qedge.registry.snapshot import create_snapshot

                snap = create_snapshot(ctx.obj or {}, message=f"pause {edge_id}")
                payload["snapshot"] = {k: v for k, v in snap.items() if k != "edges"}
            except Exception as e:
                payload["snapshot_error"] = str(e)
        except Exception as e:
            payload["write_error"] = str(e)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.pause", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.pause"})
    typer.echo(payload)


@app.command("retire")
def retire(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    reason: str | None = typer.Option(None, "--reason"),
):
    logger = logging.getLogger("qedge.registry")
    allowed = os.getenv("QEDGE_ALLOW_MUTATIONS") == "1"
    note = None if allowed else "mutations disabled (env not set)"
    payload = {"action": "registry.retire", "edge_id": edge_id, "reason": reason, "allowed": allowed, "note": note}
    logger.info("Plan registry retire", extra=payload)
    if allowed:
        try:
            cfg = (ctx.obj or {}).get("config_data") or {}
            lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
            from qedge.registry.storage.writeback import set_status as _set_status

            wb = _set_status(lake_root, edge_id=edge_id, to_status="retired", reason=reason, info=None)
            payload["writeback"] = wb
            try:
                from qedge.registry.snapshot import create_snapshot

                snap = create_snapshot(ctx.obj or {}, message=f"retire {edge_id}")
                payload["snapshot"] = {k: v for k, v in snap.items() if k != "edges"}
            except Exception as e:
                payload["snapshot_error"] = str(e)
        except Exception as e:
            payload["write_error"] = str(e)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="registry.retire", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.registry").debug("manifest_write_failed", extra={"action": "registry.retire"})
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

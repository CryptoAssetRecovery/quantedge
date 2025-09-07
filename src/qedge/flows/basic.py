from __future__ import annotations

from typing import Any, Dict, Optional
import logging
import os
from datetime import datetime, timezone

from qedge.logging import init_logging
from qedge.utils.manifest import write_manifest
from qedge.utils.hashing import content_hash_json

try:
    from prefect import flow, task
except Exception:  # pragma: no cover
    # Provide shims so imports succeed without Prefect
    def task(fn=None, **kwargs):
        if fn is None:
            def _wrap(f):
                return f
            return _wrap
        return fn

    def flow(fn=None, **kwargs):
        if fn is None:
            def _wrap(f):
                return f
            return _wrap
        return fn


@task
def plan_features_task(ctx: Dict[str, Any] | None = None,
                       set: str = "all",
                       timeframes: Optional[str] = None,
                       universe: Optional[str] = None) -> Dict[str, Any]:
    from qedge.features.planning import compute_feature_build_plan
    ctx = ctx or {}
    plan = compute_feature_build_plan(ctx_obj=ctx, set=set, timeframes=timeframes, universe=universe)
    return plan.to_dict()


@flow(name="features_hourly_plan")
def features_hourly_plan(ctx: Dict[str, Any] | None = None,
                         set: str = "all",
                         timeframes: Optional[str] = None,
                         universe: Optional[str] = None) -> Dict[str, Any]:
    # Initialize JSON logging if available
    _ctx = ctx or {}
    init_logging(level=_ctx.get("log_level", "INFO"), json_env_var="QEDGE_LOG_FORMAT", run_id=_ctx.get("run_id"))

    # Prefer structlog JSON event logging when enabled and available, else stdlib
    prefer_json = (os.getenv("QEDGE_LOG_FORMAT", "plain") or "plain").lower() == "json"
    logger_std = logging.getLogger("qedge.flow")
    try:
        import structlog  # type: ignore
        logger_struct = structlog.get_logger("qedge.flow") if prefer_json else None
    except Exception:
        logger_struct = None

    start_ts = datetime.now(timezone.utc)
    payload_start = {"set": set, "timeframes": timeframes, "universe": universe, "run_id": _ctx.get("run_id")}
    if logger_struct is not None:
        logger_struct.info("start_features_hourly_plan", **{k: v for k, v in payload_start.items() if v is not None})
    else:
        logger_std.info("start_features_hourly_plan", extra=payload_start)

    out = plan_features_task(_ctx, set, timeframes, universe)

    end_ts = datetime.now(timezone.utc)
    dur_ms = int((end_ts - start_ts).total_seconds() * 1000)
    payload_done = {"feature_set_id": out.get("feature_set_id"), "plan_hash": out.get("plan_hash"), "run_id": _ctx.get("run_id")}
    if logger_struct is not None:
        logger_struct.info("done_features_hourly_plan", **{k: v for k, v in payload_done.items() if v is not None})
    else:
        logger_std.info("done_features_hourly_plan", extra=payload_done)
    # Emit manifest for the flow path (aligns with M10 manifest convention)
    try:
        write_manifest(
            action="flow.features.plan",
            inputs={k: v for k, v in payload_start.items() if k != "run_id"},
            targets=out.get("targets_preview", []),
            target_root=out.get("target_root"),
            ctx_obj=_ctx,
            start_ts=start_ts.isoformat(),
            end_ts=end_ts.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=(out.get("targets_preview_ca") or out.get("targets_preview") or []),
        )
    except Exception:
        if logger_struct is not None:
            logger_struct.debug("manifest_write_failed", action="flow.features.plan")
        else:
            logger_std.debug("manifest_write_failed", extra={"action": "flow.features.plan"})
    return out


@task
def _silver_plan_task(ctx: dict | None = None,
                      market: bool = False,
                      macro: bool = False,
                      mixed: bool = False,
                      asof: str = "backward",
                      tolerance: str = "≤release_ts") -> dict:
    ctx = ctx or {}
    notes: list[str] = []
    if asof.lower() != "backward":
        notes.append("asof policy must be backward; overridden to backward")
        asof = "backward"
    if tolerance.strip() != "≤release_ts":
        notes.append("tolerance must be ≤release_ts; overridden")
        tolerance = "≤release_ts"
    cfg = ctx.get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root") or "data_lake"
    target_root = f"{lake_root}/silver"
    ident = {
        "action": "silver.build",
        "market": bool(market),
        "macro": bool(macro),
        "mixed": bool(mixed),
        "asof": asof,
        "tolerance": tolerance,
        "target_root": target_root,
    }
    try:
        ph = content_hash_json(ident)
    except Exception:
        ph = None
    return {
        "action": "silver.build",
        "market": bool(market),
        "macro": bool(macro),
        "mixed": bool(mixed),
        "asof": asof,
        "tolerance": tolerance,
        "target_root": target_root,
        "targets_preview": [],
        "targets_preview_ca": [],
        "plan_hash": ph,
        "notes": notes,
    }

@flow(name="silver_build_plan")
def silver_build_plan(ctx: dict | None = None,
                      market: bool = False,
                      macro: bool = False,
                      mixed: bool = False,
                      asof: str = "backward",
                      tolerance: str = "≤release_ts") -> dict:
    _ctx = ctx or {}
    init_logging(level=_ctx.get("log_level", "INFO"), json_env_var="QEDGE_LOG_FORMAT", run_id=_ctx.get("run_id"))
    prefer_json = (os.getenv("QEDGE_LOG_FORMAT", "plain") or "plain").lower() == "json"
    logger_std = logging.getLogger("qedge.flow")
    try:
        import structlog  # type: ignore
        logger_struct = structlog.get_logger("qedge.flow") if prefer_json else None
    except Exception:
        logger_struct = None
    start_ts = datetime.now(timezone.utc)
    payload_start = {"market": market, "macro": macro, "mixed": mixed, "asof": asof, "tolerance": tolerance, "run_id": _ctx.get("run_id")}
    if logger_struct is not None:
        logger_struct.info("start_silver_build_plan", **{k: v for k, v in payload_start.items() if v is not None})
    else:
        logger_std.info("start_silver_build_plan", extra=payload_start)
    out = _silver_plan_task(_ctx, market, macro, mixed, asof, tolerance)
    end_ts = datetime.now(timezone.utc)
    dur_ms = int((end_ts - start_ts).total_seconds() * 1000)
    payload_done = {"plan_hash": out.get("plan_hash"), "run_id": _ctx.get("run_id")}
    if logger_struct is not None:
        logger_struct.info("done_silver_build_plan", **{k: v for k, v in payload_done.items() if v is not None})
    else:
        logger_std.info("done_silver_build_plan", extra=payload_done)
    try:
        write_manifest(
            action="flow.silver.plan",
            inputs={k: v for k, v in payload_start.items() if k != "run_id"},
            targets=out.get("targets_preview", []),
            target_root=out.get("target_root"),
            ctx_obj=_ctx,
            start_ts=start_ts.isoformat(),
            end_ts=end_ts.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=(out.get("targets_preview_ca") or out.get("targets_preview") or []),
        )
    except Exception:
        if logger_struct is not None:
            logger_struct.debug("manifest_write_failed", action="flow.silver.plan")
        else:
            logger_std.debug("manifest_write_failed", extra={"action": "flow.silver.plan"})
    return out

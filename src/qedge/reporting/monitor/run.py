from __future__ import annotations

"""Monitoring runner (M26).

Enumerates edges, reads thresholds from registry YAML or an override file,
loads daily summaries/metrics, evaluates rules, and (optionally) pauses edges
on breach with a registry snapshot. Writes no data besides manifests/snapshots
and relies on existing table artifacts.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import os

from qedge.reporting.monitor.rules import (
    RuleResult,
    aggregate_decision,
    hit_rate_drop_pct,
    hit_rate_from_day_summary,
    half_life_shift_pct,
    ks_pvalue_below,
)
from qedge.utils.io import read_records_parquet_or_jsonl


DEFAULTS = {
    "degrade_on": {
        "hit_rate_drop_pct": 0.15,
        "half_life_shift_pct": 0.5,
        "ks_pvalue_below": 0.01,
    },
    "action": "auto_pause",
    "cooldown_days": 5,
}


def _lake_root_from_ctx(ctx_obj: Dict[str, Any] | None) -> str:
    cfg = (ctx_obj or {}).get("config_data") if isinstance(ctx_obj, dict) else None
    if isinstance(cfg, dict):
        return (cfg.get("paths", {}) or {}).get("lake_root", "data_lake")
    return "data_lake"


def _discover_edges(lake_root: str, selector: str) -> List[str]:
    # selector "live" selects live/canary; otherwise comma-separated ids
    if selector and selector != "live":
        return [e.strip() for e in selector.split(",") if e.strip()]
    out: List[str] = []
    try:
        import yaml  # type: ignore

        for p in sorted((Path(lake_root) / "registry" / "edges").glob("*.yaml")):
            try:
                data = yaml.safe_load(p.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                st = str(data.get("status", "")).lower()
                if st in {"live", "canary"}:
                    out.append(str(data.get("edge_id") or p.stem))
            except Exception:
                continue
    except Exception:
        pass
    return out


def _load_edge_monitoring_cfg(lake_root: str, edge_id: str) -> Dict[str, Any]:
    try:
        import yaml  # type: ignore

        p = Path(lake_root) / "registry" / "edges" / f"{edge_id}.yaml"
        if not p.exists():
            return DEFAULTS.copy()
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            return DEFAULTS.copy()
        m = data.get("monitoring") or {}
        if not isinstance(m, dict):
            m = {}
        # merge defaults
        out = DEFAULTS.copy()
        out["degrade_on"] = {
            **DEFAULTS.get("degrade_on", {}),
            **(m.get("degrade_on") or {}),
        }
        out["action"] = m.get("action", DEFAULTS["action"]) or DEFAULTS["action"]
        out["cooldown_days"] = int(m.get("cooldown_days", DEFAULTS["cooldown_days"]))
        return out
    except Exception:
        return DEFAULTS.copy()


def _apply_rules_override(cfg: Dict[str, Any], path: Optional[str]) -> Dict[str, Any]:
    if not path or path == "default":
        return cfg
    try:
        import yaml  # type: ignore

        p = Path(path)
        if not p.exists():
            return cfg
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            return cfg
        if isinstance(data.get("degrade_on"), dict):
            cfg["degrade_on"] = {**cfg.get("degrade_on", {}), **data["degrade_on"]}
        if "action" in data:
            cfg["action"] = data.get("action", cfg.get("action"))
        if "cooldown_days" in data:
            try:
                cfg["cooldown_days"] = int(data.get("cooldown_days"))
            except Exception:
                pass
    except Exception:
        return cfg
    return cfg


def _read_daily_summaries(lake_root: str, edge_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """Return mapping date->rows for day_summary across available days."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    root = Path(lake_root) / "gold" / "execution"
    for day_dir in sorted(root.glob("day=*") if root.exists() else []):
        date = day_dir.name.split("=", 1)[-1]
        p = day_dir / "day_summary.parquet"
        if not p.exists():
            p = day_dir / "day_summary.jsonl"
            if not p.exists():
                continue
        rows = [r for r in read_records_parquet_or_jsonl(p) if str(r.get("edge_id")) == edge_id]
        if rows:
            out[date] = rows
    return out


def _extract_daily_hit_rates(day_map: Dict[str, List[Dict[str, Any]]]) -> List[float]:
    vals: List[float] = []
    for date in sorted(day_map.keys()):
        vals.append(hit_rate_from_day_summary(day_map[date]))
    return vals


def _last_paused_ts(lake_root: str, edge_id: str) -> Optional[str]:
    """Return ISO ts of last paused event if present."""
    try:
        import yaml  # type: ignore

        p = Path(lake_root) / "registry" / "edges" / f"{edge_id}.yaml"
        if not p.exists():
            return None
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        ev = data.get("events")
        if not isinstance(ev, list):
            return None
        ts_last: Optional[str] = None
        for e in ev:
            if isinstance(e, dict) and str(e.get("to", "")).lower() == "paused" and isinstance(e.get("ts"), str):
                ts_last = e["ts"]
        return ts_last
    except Exception:
        return None


def _cooldown_active(cooldown_days: int, last_paused_ts: Optional[str], now_iso: Optional[str]) -> bool:
    if not (cooldown_days and last_paused_ts and now_iso):
        return False
    try:
        from datetime import datetime, timezone

        fmt = "%Y-%m-%dT%H:%M:%SZ"
        last = datetime.strptime(last_paused_ts, fmt).replace(tzinfo=timezone.utc)
        now = datetime.strptime(now_iso, fmt).replace(tzinfo=timezone.utc)
        delta = now - last
        return delta.days < int(cooldown_days)
    except Exception:
        return False


def evaluate_edge(
    *,
    lake_root: str,
    edge_id: str,
    monitoring_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Evaluate rules for a single edge and return a decision payload."""
    from datetime import datetime, timezone

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Gather data
    day_map = _read_daily_summaries(lake_root, edge_id)
    daily_hit_rates = _extract_daily_hit_rates(day_map)
    # Placeholder metrics for v1 (not available yet)
    half_life_cur = None
    half_life_base = None
    ks_p = None
    # Evaluate
    deg = monitoring_cfg.get("degrade_on", {}) or {}
    r1 = hit_rate_drop_pct(
        daily_hit_rates=daily_hit_rates,
        current_window=5,
        baseline_window=20,
        threshold_drop_pct=float(deg.get("hit_rate_drop_pct", DEFAULTS["degrade_on"]["hit_rate_drop_pct"])),
    )
    r2 = half_life_shift_pct(
        current=half_life_cur,
        baseline=half_life_base,
        threshold_shift_pct=float(deg.get("half_life_shift_pct", DEFAULTS["degrade_on"]["half_life_shift_pct"])),
    )
    r3 = ks_pvalue_below(
        pvalue=ks_p,
        alpha=float(deg.get("ks_pvalue_below", DEFAULTS["degrade_on"]["ks_pvalue_below"])),
    )
    breached, results = aggregate_decision([r1, r2, r3])
    # Cooldown gate
    last_pause = _last_paused_ts(lake_root, edge_id)
    cooldown_days = int(monitoring_cfg.get("cooldown_days", DEFAULTS["cooldown_days"]))
    cooldown_blocked = _cooldown_active(cooldown_days, last_pause, now_iso)
    return {
        "edge_id": edge_id,
        "now": now_iso,
        "breached": bool(breached),
        "cooldown_blocked": bool(cooldown_blocked),
        "results": results,
        "action": monitoring_cfg.get("action", DEFAULTS["action"]),
        "cooldown_days": cooldown_days,
    }


def maybe_pause_on_breach(
    *,
    lake_root: str,
    decision: Dict[str, Any],
    reason: Optional[str] = None,
    ctx_obj: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """If decision indicates breach and action=auto_pause and allowed, pause edge.

    Returns a dict summarizing action taken (or not). Non-fatal on errors.
    """
    out: Dict[str, Any] = {"status": "no_action"}
    if not decision.get("breached"):
        return out
    if decision.get("action") != "auto_pause":
        return out
    if decision.get("cooldown_blocked"):
        return {"status": "cooldown_blocked"}
    # Require explicit allowance
    allowed = os.getenv("QEDGE_ALLOW_MUTATIONS") == "1"
    if not allowed:
        return {"status": "mutations_disabled"}
    edge_id = str(decision.get("edge_id"))
    rule_reasons = ", ".join(
        [
            f"{r.get('name')}={r.get('value')}<={r.get('threshold')}"
            for r in (decision.get("results") or [])
            if r.get("breached")
        ]
    )
    try:
        # Update registry and snapshot
        from qedge.registry.storage.writeback import set_status as _set_status
        from qedge.registry.snapshot import create_snapshot

        info = {"monitor": {"decision": decision}}
        wb = _set_status(lake_root, edge_id=edge_id, to_status="paused", reason=(reason or rule_reasons), info=info)
        snap = create_snapshot(ctx_obj or {}, message=f"monitor pause {edge_id}")
        out = {"status": "paused", "writeback": wb, "snapshot": {k: v for k, v in snap.items() if k != "edges"}}
    except Exception as e:
        out = {"status": "error", "error": str(e)}
    return out


def run_monitor(
    *,
    ctx_obj: Dict[str, Any] | None,
    edges: str = "live",
    rules: str = "default",
) -> Dict[str, Any]:
    """Entry point for the monitor CLI module."""
    lake_root = _lake_root_from_ctx(ctx_obj)
    selected = _discover_edges(lake_root, edges)
    if not selected and edges and edges != "live":
        selected = [e.strip() for e in edges.split(",") if e.strip()]
    decisions: List[Dict[str, Any]] = []
    actions: List[Dict[str, Any]] = []
    for eid in selected:
        cfg = _apply_rules_override(_load_edge_monitoring_cfg(lake_root, eid), (rules if isinstance(rules, str) else None))
        dec = evaluate_edge(lake_root=lake_root, edge_id=eid, monitoring_cfg=cfg)
        decisions.append(dec)
        act = maybe_pause_on_breach(lake_root=lake_root, decision=dec, ctx_obj=ctx_obj)
        actions.append({"edge_id": eid, **act})
    return {
        "lake_root": lake_root,
        "edges": selected,
        "decisions": decisions,
        "actions": actions,
    }

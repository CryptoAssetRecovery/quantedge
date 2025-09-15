from __future__ import annotations

"""Registry enforcement helpers for transitions and validation gates (M24/C1).

This module centralizes:
- Allowed status transitions (advisory for now; CLI may opt-in to enforce).
- Validation gate evaluation based on latest report.json or fold metrics.

The goal in C1 is to provide reusable helpers without changing existing CLI
behaviors beyond using this module to compute gating decisions.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple


EdgeStatus = str


# Transition matrix (advisory; not enforced by default in CLI during C1)
ALLOWED_TRANSITIONS: Dict[Optional[EdgeStatus], tuple[EdgeStatus, ...]] = {
    None: ("draft", "candidate", "bench"),  # if no status recorded, treat as pre-init
    "draft": ("candidate",),
    "candidate": ("bench", "oos_verified"),
    "bench": ("oos_verified",),
    "oos_verified": ("canary",),
    "canary": ("live", "paused"),
    "live": ("paused", "retired"),
    "paused": ("canary", "live", "retired"),
    "retired": (),
}


def validate_transition(current: Optional[EdgeStatus], target: EdgeStatus) -> Tuple[bool, str | None]:
    """Validate a status transition against the advisory matrix.

    Returns (allowed, reason). Reason is None when allowed.
    """
    # Idempotent transitions are always allowed. Treat as no-op.
    if current is not None and current == target:
        return True, None
    allowed_to = ALLOWED_TRANSITIONS.get(current)
    if allowed_to is None:
        # Unknown current -> be conservative and block unless targeting draft/candidate/bench
        baseline = ALLOWED_TRANSITIONS.get(None, ())
        if target in baseline:
            return True, None
        return False, "invalid_current_status"
    if target in allowed_to:
        return True, None
    return False, "invalid_transition"


@dataclass
class GateResult:
    meets_gates: bool
    dsr_prob_median: float
    spa_p_median: float
    dm_p_median: float
    thresholds: Dict[str, float]
    reason: Optional[str] = None


def _validation_dir_from_cfg(cfg: dict, edge_id: str) -> Path:
    lake_root = ((cfg.get("paths") or {}).get("lake_root") or "data_lake") if isinstance(cfg, dict) else "data_lake"
    return Path(lake_root) / "gold" / edge_id / "validation"


def evaluate_validation_gates(edge_id: str, cfg: dict | None = None) -> GateResult:
    """Evaluate validation medians against configured thresholds.

    Prefers medians from report.json; falls back to fold metrics.
    Thresholds are sourced from `selection_thresholds` in the provided config.
    """
    cfg = cfg or {}
    # thresholds
    sel = (cfg.get("selection_thresholds") or {}) if isinstance(cfg, dict) else {}
    dsr_min = float(sel.get("dsr_min", 0.1) or 0.1)
    spa_alpha = float(sel.get("spa_alpha", 0.05) or 0.05)
    dm_alpha = float(sel.get("dm_alpha", 0.05) or 0.05)
    thresholds = {"dsr_min": dsr_min, "spa_alpha": spa_alpha, "dm_alpha": dm_alpha}

    val_dir = _validation_dir_from_cfg(cfg, edge_id)

    # Try report.json first
    dsr_med = spa_med = dm_med = None
    try:
        import json as _json

        rj = val_dir / "report.json"
        if rj.exists():
            obj = _json.loads(rj.read_text(encoding="utf-8"))
            if isinstance(obj, dict) and isinstance(obj.get("medians"), dict):
                med = obj["medians"]
                dsr_med = float(med.get("dsr_prob_median", 0.0) or 0.0)
                spa_med = float(med.get("spa_p_median", 1.0) or 1.0)
                dm_med = float(med.get("dm_p_median", 1.0) or 1.0)
    except Exception:
        # ignore and fall back
        pass

    # Fallback: aggregate from fold metrics
    if dsr_med is None or spa_med is None or dm_med is None:
        try:
            from qedge.validation.report import _read_fold_metrics  # type: ignore
        except Exception:  # pragma: no cover - should exist
            rows = []  # type: ignore
        else:
            rows = _read_fold_metrics(val_dir)
        if rows:
            import statistics as _stats

            dsr_vals = [float(r.get("dsr_prob", 0.0) or 0.0) for r in rows]
            spa_vals = [float(r.get("spa_p", 1.0) or 1.0) for r in rows]
            dm_vals = [float(r.get("dm_p", 1.0) or 1.0) for r in rows]
            dsr_med = _stats.median(dsr_vals) if dsr_vals else 0.0
            spa_med = _stats.median(spa_vals) if spa_vals else 1.0
            dm_med = _stats.median(dm_vals) if dm_vals else 1.0

    # Final evaluation
    if dsr_med is None or spa_med is None or dm_med is None:
        return GateResult(
            meets_gates=False,
            dsr_prob_median=0.0,
            spa_p_median=1.0,
            dm_p_median=1.0,
            thresholds=thresholds,
            reason="no_validation_found",
        )

    meets = (dsr_med >= dsr_min) and (spa_med <= spa_alpha) and (dm_med <= dm_alpha)
    reason = None
    if not meets:
        reasons = []
        if dsr_med < dsr_min:
            reasons.append("dsr_prob_below_min")
        if spa_med > spa_alpha:
            reasons.append("spa_p_above_alpha")
        if dm_med > dm_alpha:
            reasons.append("dm_p_above_alpha")
        reason = ",".join(reasons) if reasons else "gates_not_met"
    return GateResult(
        meets_gates=meets,
        dsr_prob_median=float(dsr_med),
        spa_p_median=float(spa_med),
        dm_p_median=float(dm_med),
        thresholds=thresholds,
        reason=reason,
    )


__all__ = [
    "ALLOWED_TRANSITIONS",
    "validate_transition",
    "GateResult",
    "evaluate_validation_gates",
]

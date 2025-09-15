from __future__ import annotations

"""Monitoring rules and evaluators (M26).

Minimal, dependency-light rule checks over tiny inputs. Each rule returns a
dictionary describing the observed value, threshold, breach boolean, and any
extra details needed for audit.

Supported rules (v1):
- hit_rate_drop_pct
- half_life_shift_pct (best-effort; returns non-breach if metrics unavailable)
- ks_pvalue_below (best-effort; returns non-breach if metrics unavailable)
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass
class RuleResult:
    name: str
    breached: bool
    value: Optional[float]
    threshold: Optional[float]
    details: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "breached": self.breached,
            "value": self.value,
            "threshold": self.threshold,
            "details": self.details,
        }


def hit_rate_from_day_summary(rows: Iterable[Dict[str, Any]]) -> float:
    """Compute a per-day hit-rate from day_summary rows.

    Interprets a "hit" as `pnl_net_usd > 0`. If no rows or no valid pnl data,
    returns NaN-equivalent: float('nan').
    """
    import math

    recs = list(rows)
    if not recs:
        return float("nan")
    total = 0
    wins = 0
    for r in recs:
        try:
            pnl = float(r.get("pnl_net_usd", 0.0))
        except Exception:
            continue
        total += 1
        if pnl > 0:
            wins += 1
    if total == 0:
        return float("nan")
    return wins / total


def rolling_window(values: List[float], n: int) -> List[float]:
    """Return the last n finite values from the list (right-aligned)."""
    import math

    finite = [v for v in values if isinstance(v, (int, float)) and not math.isnan(v)]
    if n <= 0:
        return []
    if len(finite) <= n:
        return finite
    return finite[-n:]


def hit_rate_drop_pct(
    *,
    daily_hit_rates: List[float],
    current_window: int = 5,
    baseline_window: int = 20,
    threshold_drop_pct: float = 0.15,
) -> RuleResult:
    """Compare current vs baseline mean hit-rate and flag drop >= threshold.

    Returns RuleResult with details including both means and the computed drop.
    If insufficient data, returns non-breach with `reason: insufficient_data`.
    """
    import math
    name = "hit_rate_drop_pct"
    cur_vals = rolling_window(daily_hit_rates, current_window)
    base_vals = rolling_window(daily_hit_rates[:-len(cur_vals) or None], baseline_window)
    if not cur_vals or not base_vals:
        return RuleResult(name, False, None, threshold_drop_pct, {"reason": "insufficient_data"})
    cur_mean = sum(cur_vals) / len(cur_vals)
    base_mean = sum(base_vals) / len(base_vals)
    drop = max(0.0, base_mean - cur_mean)
    breached = (drop >= threshold_drop_pct)
    return RuleResult(
        name=name,
        breached=breached,
        value=drop,
        threshold=threshold_drop_pct,
        details={
            "current_mean": cur_mean,
            "baseline_mean": base_mean,
            "n_current": len(cur_vals),
            "n_baseline": len(base_vals),
        },
    )


def half_life_shift_pct(
    *,
    current: Optional[float],
    baseline: Optional[float],
    threshold_shift_pct: float = 0.5,
) -> RuleResult:
    """Flag if relative shift in half-life exceeds threshold.

    If either value is missing/unusable, returns non-breach with reason.
    """
    name = "half_life_shift_pct"
    try:
        if current is None or baseline is None:
            return RuleResult(name, False, None, threshold_shift_pct, {"reason": "metric_unavailable"})
        if baseline == 0:
            return RuleResult(name, False, None, threshold_shift_pct, {"reason": "baseline_zero"})
        rel_shift = abs((current - baseline) / baseline)
        return RuleResult(name, rel_shift >= threshold_shift_pct, rel_shift, threshold_shift_pct, {})
    except Exception as e:
        return RuleResult(name, False, None, threshold_shift_pct, {"reason": f"error: {e}"})


def ks_pvalue_below(*, pvalue: Optional[float], alpha: float = 0.01) -> RuleResult:
    """Flag if KS p-value is below alpha; missing p-value is non-breach."""
    name = "ks_pvalue_below"
    try:
        if pvalue is None:
            return RuleResult(name, False, None, alpha, {"reason": "metric_unavailable"})
        return RuleResult(name, pvalue < alpha, pvalue, alpha, {})
    except Exception as e:
        return RuleResult(name, False, None, alpha, {"reason": f"error: {e}"})


def aggregate_decision(results: List[RuleResult]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Aggregate rule results: breach if any rule breached; return JSON-ready list."""
    any_breach = any(r.breached for r in results)
    return any_breach, [r.to_dict() for r in results]


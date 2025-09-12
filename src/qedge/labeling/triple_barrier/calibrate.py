from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

from .core import compute_triple_barrier, LabelRecord


def suggest_barriers(
    prices: List[float],
    *,
    ts_utc: List[str] | None = None,
    vol_horizon: int = 20,
    max_hold: int = 40,
    grid: Iterable[Tuple[float, float]] | None = None,
    vol_estimator: str = "std",
    ewma_span: int = 20,
) -> Dict[str, float]:
    """Grid search a small set of (pt_mult, sl_mult) for balanced PT/SL.

    Returns a dict with pt_mult and sl_mult suggestions. Designed for tiny sequences.
    """
    if not prices or len(prices) < 10:
        return {"pt_mult": 1.5, "sl_mult": 1.0}
    if grid is None:
        cands: List[Tuple[float, float]] = []
        for pt in (0.5, 1.0, 1.5, 2.0):
            for sl in (0.5, 1.0, 1.5, 2.0):
                cands.append((pt, sl))
        grid = cands
    best = None
    best_score = (10**9, 10**9)  # (imbalance, timeouts)
    for pt_mult, sl_mult in grid:
        recs: List[LabelRecord] = compute_triple_barrier(
            prices=prices,
            ts_utc=ts_utc,
            vol_horizon=vol_horizon,
            pt_mult=pt_mult,
            sl_mult=sl_mult,
            max_hold=max_hold,
            vol_estimator=vol_estimator,
            ewma_span=ewma_span,
        )
        pos = sum(1 for r in recs if r.label == 1)
        neg = sum(1 for r in recs if r.label == -1)
        to = sum(1 for r in recs if r.label == 0)
        imbalance = abs(pos - neg)
        score = (imbalance, to)
        if score < best_score:
            best_score = score
            best = (pt_mult, sl_mult)
    if best is None:
        return {"pt_mult": 1.5, "sl_mult": 1.0}
    return {"pt_mult": float(best[0]), "sl_mult": float(best[1])}


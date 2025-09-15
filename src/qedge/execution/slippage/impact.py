from __future__ import annotations

from typing import Dict, Any


def impact_fill_price(decision_ref_px: float, side: str, qty: float, *, impact_bps: float = 2.0) -> float:
    """Very small placeholder for an impact model.

    Applies a fixed impact in bps regardless of qty to keep the scaffold simple.
    """
    sgn = 1.0 if str(side).upper() == "BUY" else -1.0
    return float(decision_ref_px * (1.0 + sgn * (impact_bps / 10000.0)))


def is_and_slippage_bps(decision_ref_px: float, fill_px: float, side: str) -> Dict[str, Any]:
    sgn = 1.0 if str(side).upper() == "BUY" else -1.0
    rel = (fill_px - decision_ref_px) / decision_ref_px
    is_bps = rel * 10000.0 * sgn
    return {
        "is_bps": float(is_bps),
        "slippage_bps": float(abs(rel) * 10000.0),
    }


from __future__ import annotations

from typing import Dict, Any


def halfspread_fill_price(decision_ref_px: float, side: str, *, halfspread_bps: float = 1.0) -> float:
    """Return a simulated fill price at mid ± half-spread.

    - side: "BUY" or "SELL"
    - halfspread_bps: half the spread in basis points (default 1bp)
    """
    sgn = 1.0 if str(side).upper() == "BUY" else -1.0
    return float(decision_ref_px * (1.0 + sgn * (halfspread_bps / 10000.0)))


def is_and_slippage_bps(decision_ref_px: float, fill_px: float, side: str) -> Dict[str, Any]:
    """Compute implementation shortfall and slippage in bps.

    Convention: positive IS bps indicates a cost (worse than decision price).
    """
    sgn = 1.0 if str(side).upper() == "BUY" else -1.0
    rel = (fill_px - decision_ref_px) / decision_ref_px
    is_bps = rel * 10000.0 * sgn
    return {
        "is_bps": float(is_bps),
        "slippage_bps": float(abs(rel) * 10000.0),
    }


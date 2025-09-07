from __future__ import annotations

"""Minimal market feature computations (pure-Python, tiny datasets).

These routines are intentionally dependency-light to support golden/synthetic
unit tests without requiring Polars/Pandas. They operate over in-memory lists
of bar dictionaries with keys: symbol, timeframe, ts_utc, close.
"""

from typing import Dict, Iterable, List


def _rolling_window(values: List[float], window: int) -> List[List[float]]:
    out: List[List[float]] = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        out.append(values[start : i + 1])
    return out


def _stdev(xs: List[float]) -> float:
    n = len(xs)
    if n <= 1:
        return 0.0
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return var ** 0.5


def compute_market_features(bars: Iterable[Dict]) -> List[Dict]:
    """Compute a minimal set of market features for small bar sequences.

    Inputs: iterable of dicts with keys: symbol, timeframe, ts_utc, close (float)
    Outputs: same rows with feature keys: ret_1, ret_5, rv_20, dd_60, z_20
    """
    rows = list(bars)
    closes = [float(r.get("close", 0.0)) for r in rows]
    rets: List[float] = []
    for i, c in enumerate(closes):
        if i == 0 or closes[i - 1] == 0:
            rets.append(0.0)
        else:
            rets.append((c / closes[i - 1]) - 1.0)

    # ret_1 and ret_5 (sum of last n simple returns)
    ret_1 = rets[:]
    ret_5: List[float] = []
    for i in range(len(rets)):
        start = max(0, i - 4)
        ret_5.append(sum(rets[start : i + 1]))

    # rv_20: stdev of last 20 simple returns (close-to-close)
    rv_20: List[float] = []
    windows_20 = _rolling_window(rets, 20)
    for w in windows_20:
        rv_20.append(_stdev(w))

    # dd_60: drawdown from rolling max of last 60 closes, as pct
    dd_60: List[float] = []
    for i in range(len(closes)):
        start = max(0, i - 59)
        m = max(closes[start : i + 1]) if (i - start) >= 0 else closes[i]
        dd = 0.0 if m == 0 else (closes[i] / m) - 1.0
        dd_60.append(dd)

    # z_20: rolling z-score of close using mean/stdev of last 20 closes
    z_20: List[float] = []
    windows_close_20 = _rolling_window(closes, 20)
    for w in windows_close_20:
        if len(w) <= 1:
            z_20.append(0.0)
        else:
            m = sum(w) / len(w)
            sd = _stdev(w)
            z = 0.0 if sd == 0 else (w[-1] - m) / sd
            z_20.append(z)

    out: List[Dict] = []
    for i, r in enumerate(rows):
        j = dict(r)
        j.update({
            "ret_1": float(ret_1[i]),
            "ret_5": float(ret_5[i]),
            "rv_20": float(rv_20[i]),
            "dd_60": float(dd_60[i]),
            "z_20": float(z_20[i]),
        })
        out.append(j)
    return out

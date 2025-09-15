from __future__ import annotations

"""Deterministic plotting helpers for validation reports.

All functions return data URIs (base64-encoded PNG) to embed in HTML without
external file dependencies. If matplotlib is unavailable, helpers return an
empty string so callers can gracefully skip embedding.
"""

from typing import Iterable, List
import base64
import io


def _mpl_import():
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless, deterministic
        import matplotlib.pyplot as plt  # type: ignore
        return matplotlib, plt
    except Exception:
        return None, None


def _to_data_uri(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def equity_curve_uri(returns: Iterable[float]) -> str:
    """Return a data URI PNG for equity curve built from returns.

    Cumulative PnL with starting equity 0, showing cumulative sum for simplicity.
    """
    _, plt = _mpl_import()
    if plt is None:
        return ""
    r = list(float(x) for x in returns)
    if not r:
        return ""
    c = []
    s = 0.0
    for x in r:
        s += float(x)
        c.append(s)
    fig, ax = plt.subplots(figsize=(5.0, 2.2))
    ax.plot(c, color="#1f77b4", linewidth=1.5)
    ax.set_title("Equity (cumulative PnL)", fontsize=10)
    ax.set_xlabel("Step", fontsize=8)
    ax.set_ylabel("PnL", fontsize=8)
    ax.grid(True, alpha=0.2)
    uri = _to_data_uri(fig)
    plt.close(fig)
    return uri


def drawdown_curve_uri(returns: Iterable[float]) -> str:
    """Return a data URI PNG for drawdown curve from returns.

    Drawdown computed on cumulative PnL series.
    """
    _, plt = _mpl_import()
    if plt is None:
        return ""
    r = list(float(x) for x in returns)
    if not r:
        return ""
    c = []
    s = 0.0
    for x in r:
        s += float(x)
        c.append(s)
    peak = float('-inf')
    dd: List[float] = []
    for v in c:
        peak = max(peak, v)
        dd.append(v - peak)
    fig, ax = plt.subplots(figsize=(5.0, 2.2))
    ax.plot(dd, color="#d62728", linewidth=1.5)
    ax.set_title("Drawdown", fontsize=10)
    ax.set_xlabel("Step", fontsize=8)
    ax.set_ylabel("PnL from peak", fontsize=8)
    ax.grid(True, alpha=0.2)
    uri = _to_data_uri(fig)
    plt.close(fig)
    return uri


def return_hist_uri(returns: Iterable[float], *, bins: int = 20) -> str:
    """Return a data URI PNG for a return distribution histogram."""
    _, plt = _mpl_import()
    if plt is None:
        return ""
    r = list(float(x) for x in returns)
    if not r:
        return ""
    fig, ax = plt.subplots(figsize=(5.0, 2.2))
    ax.hist(r, bins=bins, color="#2ca02c", alpha=0.8, edgecolor="#1b5e20")
    ax.set_title("Return distribution", fontsize=10)
    ax.set_xlabel("Return", fontsize=8)
    ax.set_ylabel("Count", fontsize=8)
    ax.grid(True, alpha=0.2)
    uri = _to_data_uri(fig)
    plt.close(fig)
    return uri


__all__ = [
    "equity_curve_uri",
    "drawdown_curve_uri",
    "return_hist_uri",
]


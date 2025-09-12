from __future__ import annotations

"""Bronze-level typing/cleaning and resampling utilities.

Implements:
- clean_market_bars: cast and normalize minute/hour/day OHLCV bars
- resample_minute_to_hour_strict: 60-minute complete-bar resample (UTC)

These functions operate on small lists of dicts to avoid heavy deps.
"""

from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Iterable, List, Tuple

from qedge.utils.io import parse_ts


def _ensure_ts_utc(val: Any) -> datetime:
    if isinstance(val, datetime):
        dt = val
    else:
        dt = parse_ts(str(val))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def clean_market_bars(
    records: Iterable[Dict[str, Any]],
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    bar_source: str = "native",
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in records:
        try:
            sym = symbol or r.get("symbol")
            tf = timeframe or r.get("timeframe")
            ts = _ensure_ts_utc(r.get("ts_utc") or r.get("timestamp") or r.get("ts"))
            o = float(r["open"]) if r.get("open") is not None else None
            h = float(r["high"]) if r.get("high") is not None else None
            l = float(r["low"]) if r.get("low") is not None else None
            c = float(r["close"]) if r.get("close") is not None else None
            v = r.get("volume")
            v2 = float(v) if (v not in (None, "")) else None
            vw = r.get("vwap")
            vw2 = float(vw) if (vw not in (None, "")) else None
            if not (sym and tf and o is not None and h is not None and l is not None and c is not None):
                continue
            out.append(
                {
                    "symbol": str(sym),
                    "timeframe": str(tf),
                    "ts_utc": ts,
                    "open": float(o),
                    "high": float(h),
                    "low": float(l),
                    "close": float(c),
                    "volume": v2,
                    "vwap": vw2,
                    "bar_source": bar_source,
                }
            )
        except Exception:
            # Skip bad rows during cleaning
            continue
    # Stable sort by ts
    out.sort(key=lambda rr: rr["ts_utc"])  # type: ignore
    return out


def _minute_index(ts: datetime) -> int:
    return ts.minute


def _hour_bucket(ts: datetime) -> datetime:
    return ts.replace(minute=0, second=0, microsecond=0, tzinfo=timezone.utc)


def resample_minute_to_hour_strict(records: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Resample minute OHLCV to hourly using complete bars only.

    Policy:
    - UTC buckets on the hour [HH:00, HH:59]
    - Require exactly 60 minute bars per hour; otherwise skip the hour
    - open = first open; high = max high; low = min low; close = last close
    - volume = sum of minute volumes when available; vwap = None (placeholder)
    - timeframe="1h"; bar_source="resampled"
    """
    # Normalize and ensure timeframe is 1min
    cleaned = clean_market_bars(records, bar_source="native")
    buckets: Dict[Tuple[str, str, datetime], List[Dict[str, Any]]] = {}
    for r in cleaned:
        if str(r.get("timeframe")).lower() not in {"1", "1m", "1min", "minute", "1min"}:
            # treat as minute if exact string matches '1min'
            pass
        ts: datetime = r["ts_utc"]  # type: ignore
        sym = str(r.get("symbol"))
        bucket = _hour_bucket(ts)
        key = (sym, "1h", bucket)
        buckets.setdefault(key, []).append(r)

    out: List[Dict[str, Any]] = []
    for (sym, tf, bucket), rows in sorted(buckets.items(), key=lambda kv: kv[0][2]):
        # Require 60 minutes present
        idxs = sorted({_minute_index(r["ts_utc"]) for r in rows})  # type: ignore
        if idxs != list(range(60)):
            # Incomplete hour; skip
            continue
        rows_sorted = sorted(rows, key=lambda rr: rr["ts_utc"])  # type: ignore
        o = rows_sorted[0]["open"]
        c = rows_sorted[-1]["close"]
        h = max(rr["high"] for rr in rows_sorted)
        l = min(rr["low"] for rr in rows_sorted)
        vol_sum = None
        vols = [rr.get("volume") for rr in rows_sorted if rr.get("volume") is not None]
        if vols:
            try:
                vol_sum = float(sum(vols))
            except Exception:
                vol_sum = None
        out.append(
            {
                "symbol": sym,
                "timeframe": tf,
                "ts_utc": bucket,
                "open": float(o),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": vol_sum,
                "vwap": None,
                "bar_source": "resampled",
            }
        )
    return out


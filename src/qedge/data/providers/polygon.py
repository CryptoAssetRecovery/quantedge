from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List

from qedge.data.providers.base import load_fixture_csv


def load_minute_fixture_records(symbol: str, *, fixtures_dir: Path) -> List[Dict]:
    """Load Polygon minute (1min) OHLCV fixture records for a symbol.

    Expected CSV columns: ts_utc, open, high, low, close, volume
    Location: <fixtures_dir>/polygon/minute/<SYMBOL>_1min.csv
    """
    path = fixtures_dir / "polygon" / "minute" / f"{symbol}_1min.csv"
    return [
        {
            **row,
            "symbol": row.get("symbol") or symbol,
            "timeframe": row.get("timeframe") or "1min",
        }
        for row in load_fixture_csv(path)
    ]


def filter_since(records: Iterable[Dict], *, since: str | None) -> List[Dict]:
    if not since:
        return list(records)
    from qedge.utils.io import parse_ts
    cutoff = parse_ts(f"{since}T00:00:00Z")
    out: List[Dict] = []
    for r in records:
        ts = r.get("ts_utc") or r.get("timestamp") or r.get("ts")
        dt = parse_ts(ts) if isinstance(ts, str) else ts
        if dt >= cutoff:
            out.append(r)
    return out


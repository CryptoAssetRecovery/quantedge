from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List

from qedge.data.providers.base import load_fixture_csv


def load_eod_fixture_records(symbol: str, *, fixtures_dir: Path) -> List[Dict]:
    """Load Tiingo EOD (1d) OHLCV fixture records for a symbol.

    Expected CSV columns: ts_utc, open, high, low, close, volume
    Location: <fixtures_dir>/tiingo/eod/<SYMBOL>_1d.csv
    """
    path = fixtures_dir / "tiingo" / "eod" / f"{symbol}_1d.csv"
    return [
        {
            **row,
            "symbol": row.get("symbol") or symbol,
            "timeframe": row.get("timeframe") or "1d",
            # Ensure types remain strings for IO helper; parsing happens when grouping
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


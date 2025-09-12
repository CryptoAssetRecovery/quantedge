from __future__ import annotations

from pathlib import Path
from datetime import timezone

from qedge.data.transforms.bronze import clean_market_bars, resample_minute_to_hour_strict
from qedge.validation.bronze import validate_market_bars_records
from qedge.utils.io import read_csv_records, parse_ts


def _load_golden_minute_records() -> list[dict]:
    path = Path("tests/data/golden/bronze/market_bars/symbol=SPY/timeframe=1min/dt=2025-01-02/part-0000.csv")
    assert path.exists(), f"missing golden file: {path}"
    rows = read_csv_records(path)
    # Attach symbol/timeframe as expected
    for r in rows:
        r.setdefault("symbol", "SPY")
        r.setdefault("timeframe", "1min")
        r["ts_utc"] = parse_ts(r["ts_utc"])  # ensure tz-aware
    return rows


def test_clean_and_validate_market_bars_structural():
    rows = _load_golden_minute_records()
    cleaned = clean_market_bars(rows)
    assert len(cleaned) == len(rows)
    # Ensure timezone-aware UTC and ordering
    assert cleaned[0]["ts_utc"].tzinfo is not None
    assert cleaned[0]["ts_utc"].tzinfo.utcoffset(cleaned[0]["ts_utc"]) == timezone.utc.utcoffset(cleaned[0]["ts_utc"])  # type: ignore
    # Structural validation should pass with 0 errors (pandera optional)
    v = validate_market_bars_records(cleaned)
    assert v["errors"] == 0


def test_resample_minute_to_hour_strict_complete_and_incomplete():
    rows = _load_golden_minute_records()
    cleaned = clean_market_bars(rows)
    hourly = resample_minute_to_hour_strict(cleaned)
    # Expect one hourly bar for 10:00; 11:00 is incomplete and skipped
    ts0 = hourly[0]["ts_utc"]
    assert ts0.hour == 10 and ts0.minute == 0
    assert len(hourly) == 1
    r0 = hourly[0]
    # Check OHLC aggregation
    assert abs(r0["open"] - 100.00) < 1e-9
    assert abs(r0["close"] - 100.61) < 1e-9
    assert abs(r0["high"] - 100.64) < 1e-9
    assert abs(r0["low"] - 99.95) < 1e-9
    # Volume aggregated
    assert abs(r0["volume"] - 60000.0) < 1e-9
    assert r0["bar_source"] == "resampled"
    assert r0["timeframe"] == "1h"


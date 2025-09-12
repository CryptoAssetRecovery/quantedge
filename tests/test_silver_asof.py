from __future__ import annotations

from datetime import datetime, timezone

from qedge.data.joins import backward_asof_macro_to_market, et_to_utc, parse_release_time_et


def _dt(s: str) -> datetime:
    from qedge.utils.io import parse_ts
    return parse_ts(s)


def test_et_to_utc_conversion_standard_time():
    # Jan 2 uses standard time (UTC-5)
    d = _dt("2025-01-02T00:00:00Z").date()
    rel = parse_release_time_et("08:30:00")
    assert str(et_to_utc(d, rel)).startswith("2025-01-02 13:30:00+00:00")


def test_backward_asof_leak_safe_release_gate():
    # Two bars around release
    bars = [
        {"symbol": "SPY", "timeframe": "1min", "ts_utc": _dt("2025-01-02T13:29:00Z"), "open": 1, "high": 1, "low": 1, "close": 1, "bar_source": "native"},
        {"symbol": "SPY", "timeframe": "1min", "ts_utc": _dt("2025-01-02T13:31:00Z"), "open": 1, "high": 1, "low": 1, "close": 1, "bar_source": "native"},
    ]
    # One macro obs released at 08:30 ET on the same date; asof equals release time
    macros = [
        {
            "series_id": "CPI",
            "ts_utc": _dt("2025-01-02T00:00:00Z"),
            "value": 3.2,
            "vintage_date": _dt("2025-01-02T00:00:00Z"),
            "asof_ts_utc": _dt("2025-01-02T13:30:00Z"),
            "release_ts_et": "08:30:00",
        }
    ]
    out = backward_asof_macro_to_market(bars, macros)
    pre = [r for r in out if str(r["ts_utc"]).startswith("2025-01-02 13:29:")][0]
    post = [r for r in out if str(r["ts_utc"]).startswith("2025-01-02 13:31:")][0]
    assert pre.get("macro_value") is None
    assert abs(post.get("macro_value") - 3.2) < 1e-12


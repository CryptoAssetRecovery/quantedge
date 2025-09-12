from __future__ import annotations

"""
Bronze table schemas (Pandera, optional) and lightweight validators.

Pandera and pandas are optional. When unavailable, validators perform
structural checks on dict records and return summaries without raising.
"""

from datetime import datetime, date, time, timezone
from typing import Any, Dict, List, Tuple, Optional


def _have_pandera() -> Tuple[bool, Optional[Any], Optional[Any]]:
    try:
        import pandas as pd  # type: ignore
        import pandera as pa  # type: ignore
        return True, pd, pa
    except Exception:
        return False, None, None


def market_bars_schema() -> Any:
    """Return a Pandera DataFrameSchema for bronze.market_bars when available.

    Columns: symbol, timeframe, ts_utc, open, high, low, close, volume?, vwap?, bar_source
    """
    ok, _pd, pa = _have_pandera()
    if not ok:
        return None
    return pa.DataFrameSchema(
        {
            "symbol": pa.Column(pa.String, nullable=False),
            "timeframe": pa.Column(pa.String, nullable=False),
            "ts_utc": pa.Column(pa.DateTime, nullable=False),
            "open": pa.Column(pa.Float, nullable=False),
            "high": pa.Column(pa.Float, nullable=False),
            "low": pa.Column(pa.Float, nullable=False),
            "close": pa.Column(pa.Float, nullable=False),
            "volume": pa.Column(pa.Float, nullable=True),
            "vwap": pa.Column(pa.Float, nullable=True),
            "bar_source": pa.Column(pa.String, nullable=False),
        },
        strict=False,
        coerce=True,
    )


def macro_series_schema() -> Any:
    """Return a Pandera DataFrameSchema for bronze.macro_series when available.

    Columns: series_id, ts_utc, value, vintage_date, asof_ts_utc, release_ts_et
    """
    ok, _pd, pa = _have_pandera()
    if not ok:
        return None
    return pa.DataFrameSchema(
        {
            "series_id": pa.Column(pa.String, nullable=False),
            "ts_utc": pa.Column(pa.DateTime, nullable=False),
            "value": pa.Column(pa.Float, nullable=False),
            "vintage_date": pa.Column(pa.DateTime, nullable=False),
            "asof_ts_utc": pa.Column(pa.DateTime, nullable=False),
            "release_ts_et": pa.Column(pa.String, nullable=False),
        },
        strict=False,
        coerce=True,
    )


def _is_tz_aware_utc(dt: Any) -> bool:
    try:
        return isinstance(dt, datetime) and dt.tzinfo is not None and dt.tzinfo.utcoffset(dt) == timezone.utc.utcoffset(dt)
    except Exception:
        return False


def validate_market_bars_records(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate bronze.market_bars either via Pandera or lightweight checks.

    Returns a summary dict with counts and notes. Does not raise in non-pandera path.
    """
    ok, pd, pa = _have_pandera()
    summary = {"checked": len(records), "errors": 0, "notes": []}  # type: ignore
    required = {"symbol", "timeframe", "ts_utc", "open", "high", "low", "close", "bar_source"}
    if ok:
        try:
            df = pd.DataFrame.from_records(records)
            schema = market_bars_schema()
            _ = schema.validate(df, lazy=True)  # type: ignore
            return summary | {"backend": "pandera"}
        except Exception as e:
            return summary | {"backend": "pandera", "errors": len(getattr(e, "failure_cases", [])), "notes": [str(e)]}
    # Fallback structural checks
    errs = 0
    for r in records:
        if not required.issubset(r.keys()):
            errs += 1
            continue
        if not _is_tz_aware_utc(r["ts_utc"]):
            errs += 1
            continue
        for k in ("open", "high", "low", "close"):
            if not isinstance(r.get(k), (int, float)):
                errs += 1
                break
    return summary | {"backend": "structural", "errors": errs}


def validate_macro_series_records(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok, pd, pa = _have_pandera()
    summary = {"checked": len(records), "errors": 0, "notes": []}
    required = {"series_id", "ts_utc", "value", "vintage_date", "asof_ts_utc", "release_ts_et"}
    if ok:
        try:
            df = pd.DataFrame.from_records(records)
            schema = macro_series_schema()
            _ = schema.validate(df, lazy=True)  # type: ignore
            return summary | {"backend": "pandera"}
        except Exception as e:
            return summary | {"backend": "pandera", "errors": len(getattr(e, "failure_cases", [])), "notes": [str(e)]}
    errs = 0
    for r in records:
        if not required.issubset(r.keys()):
            errs += 1
            continue
        if not _is_tz_aware_utc(r["ts_utc"]) or not _is_tz_aware_utc(r["asof_ts_utc"]):
            errs += 1
            continue
        if not isinstance(r.get("value"), (int, float)):
            errs += 1
    return summary | {"backend": "structural", "errors": errs}


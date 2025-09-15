from __future__ import annotations

"""Leak-safe backward ASOF join utilities.

These helpers operate on small lists of dicts to avoid heavy deps and are
intended for golden/synthetic validation.
"""

from datetime import datetime, date, time, timedelta, timezone
try:  # Python 3.9+
    from zoneinfo import ZoneInfo  # type: ignore
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore
from typing import Any, Dict, Iterable, List, Optional, Tuple


def et_to_utc(dt_d: date, t_et: time) -> datetime:
    """Convert ET clock time on a given date to UTC, DST-aware when ZoneInfo is available.

    Fallback preserves previous behavior (assumes UTC−05:00) to keep golden tests stable
    when zoneinfo is unavailable.
    """
    dt_local = datetime(dt_d.year, dt_d.month, dt_d.day, t_et.hour, t_et.minute, t_et.second)
    if ZoneInfo is not None:
        dt_local = dt_local.replace(tzinfo=ZoneInfo("America/New_York"))
    else:
        # Fallback: assume standard time (UTC−05:00)
        dt_local = dt_local.replace(tzinfo=timezone(timedelta(hours=-5)))
    return dt_local.astimezone(timezone.utc)


def parse_release_time_et(s: str) -> time:
    hh, mm, ss = (s.split(":") + ["0", "0"])[:3]
    return time(int(hh), int(mm), int(ss))


def backward_asof_macro_to_market(
    market_rows: Iterable[Dict[str, Any]],
    macro_rows: Iterable[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Join macro series to market bars with backward ASOF + release bound.

    Rules:
    - For each market bar at ts_b, select macro obs m where:
        m.ts_utc <= ts_b AND m.asof_ts_utc <= ts_b AND release_ts_utc(m) <= ts_b
      then choose the observation with the latest ts_utc (tie-breaker asof_ts_utc).
    - If none match (e.g., before release), macro_value is None.
    - Adds fields: macro_series_id, macro_value, macro_ts_utc, macro_vintage_date, macro_release_ts_utc
    """
    # Precompute release_ts_utc for macro rows
    macros: List[Tuple[datetime, datetime, Dict[str, Any]]] = []
    for m in macro_rows:
        ts_m: datetime = m["ts_utc"]  # type: ignore
        asof_m: datetime = m["asof_ts_utc"]  # type: ignore
        rel_et: str = m.get("release_ts_et") or "08:30:00"
        rel_time = parse_release_time_et(rel_et)
        rel_utc = et_to_utc(ts_m.date(), rel_time)
        m2 = dict(m)
        m2["release_ts_utc"] = rel_utc
        macros.append((ts_m, asof_m, m2))
    # Sort by ts_utc asc then asof asc
    macros.sort(key=lambda t: (t[0], t[1]))

    out: List[Dict[str, Any]] = []
    for b in market_rows:
        ts_b: datetime = b["ts_utc"]  # type: ignore
        best: Optional[Dict[str, Any]] = None
        for ts_m, asof_m, m in macros:
            if ts_m <= ts_b and asof_m <= ts_b and m["release_ts_utc"] <= ts_b:
                if best is None or (ts_m, asof_m) >= (best["macro_ts_utc"], best["macro_asof_ts_utc"]):
                    best = {
                        "macro_series_id": m.get("series_id"),
                        "macro_value": m.get("value"),
                        "macro_ts_utc": ts_m,
                        "macro_asof_ts_utc": asof_m,
                        "macro_vintage_date": m.get("vintage_date"),
                        "macro_release_ts_utc": m.get("release_ts_utc"),
                    }
        row = dict(b)
        if best is not None:
            row.update(best)
        else:
            # ensure macro fields exist as None for clarity
            row.update({
                "macro_series_id": None,
                "macro_value": None,
                "macro_ts_utc": None,
                "macro_asof_ts_utc": None,
                "macro_vintage_date": None,
                "macro_release_ts_utc": None,
            })
        out.append(row)
    return out

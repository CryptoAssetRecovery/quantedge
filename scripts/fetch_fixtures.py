#!/usr/bin/env python3
"""
Fetch real market data from Tiingo (daily) and Polygon (minute) into fixture CSVs
compatible with qedge's offline ingest-run.

Usage examples:

  # Tiingo daily EOD for SPY and IVV since 2015-01-01
  TIINGO_KEY=... python scripts/fetch_fixtures.py tiingo --symbols SPY,IVV --start 2015-01-01

  # Polygon 1-minute bars for SPY since 2024-01-01
  POLYGON_KEY=... python scripts/fetch_fixtures.py polygon --symbols SPY --start 2024-01-01 --end 2025-01-01

Output paths:
  tests/data/fixtures/tiingo/eod/<SYMBOL>_1d.csv
  tests/data/fixtures/polygon/minute/<SYMBOL>_1min.csv

CSV schema (headers): ts_utc,open,high,low,close,volume
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Iterable, Dict, List, Optional

try:
    # Python 3.11+: use stdlib HTTP
    from urllib.request import Request, urlopen
    from urllib.parse import urlencode
except Exception as e:  # pragma: no cover
    print(f"Failed to import urllib: {e}", file=sys.stderr)
    sys.exit(2)


FIXTURES_ROOT = Path("tests/data/fixtures")


def iso_utc_from_epoch_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_csv(records: Iterable[Dict], out_path: Path) -> None:
    records = list(records)
    ensure_parent(out_path)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["ts_utc", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        for r in records:
            writer.writerow({
                "ts_utc": r["ts_utc"],
                "open": r.get("open"),
                "high": r.get("high"),
                "low": r.get("low"),
                "close": r.get("close"),
                "volume": r.get("volume"),
            })


def http_get_json(url: str, headers: Optional[Dict[str, str]] = None) -> Dict:
    req = Request(url, headers=headers or {})
    with urlopen(req) as resp:
        data = resp.read()
        if resp.headers.get("Content-Type", "").startswith("application/json") or data.strip().startswith(b"{"):
            return json.loads(data)
        # Some endpoints might return arrays directly
        try:
            return json.loads(data)
        except Exception:
            return {"data": json.loads(data)}


def fetch_tiingo_daily(symbol: str, start: str, end: Optional[str] = None, token: Optional[str] = None) -> List[Dict]:
    token = token or os.environ.get("TIINGO_KEY")
    if not token:
        raise RuntimeError("TIINGO_KEY not set in environment")
    base = f"https://api.tiingo.com/tiingo/daily/{symbol}/prices"
    params = {
        "startDate": start,
        **({"endDate": end} if end else {}),
        "columns": "open,high,low,close,volume,adjClose",
        "resampleFreq": "daily",
        "format": "json",
        "token": token,
    }
    url = base + "?" + urlencode(params)
    payload = http_get_json(url)
    rows = payload if isinstance(payload, list) else payload.get("data", [])
    out: List[Dict] = []
    for r in rows:
        # Tiingo returns date as ISO date/time string under 'date'
        dt_raw = r.get("date") or r.get("timestamp") or r.get("ts")
        if not dt_raw:
            continue
        # Normalize to 00:00:00Z for daily bars
        try:
            if isinstance(dt_raw, str):
                s = dt_raw.rstrip("Z")
                # Some Tiingo responses have full ISO; others just date
                if "T" in s:
                    dt = datetime.fromisoformat(s)
                else:
                    dt = datetime.fromisoformat(s + "T00:00:00")
            else:
                dt = datetime.fromtimestamp(float(dt_raw), tz=timezone.utc)
        except Exception:
            # best-effort
            dt = datetime.utcnow().replace(tzinfo=timezone.utc)
        ts_utc = dt.replace(tzinfo=timezone.utc, hour=0, minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "Z")
        out.append({
            "ts_utc": ts_utc,
            "open": r.get("open"),
            "high": r.get("high"),
            "low": r.get("low"),
            "close": r.get("adjClose") or r.get("close"),
            "volume": r.get("volume"),
        })
    # Ensure sort asc and unique by ts
    out.sort(key=lambda x: x["ts_utc"]) 
    dedup: Dict[str, Dict] = {rec["ts_utc"]: rec for rec in out}
    return list(dedup.values())


def fetch_polygon_minute(symbol: str, start: str, end: Optional[str] = None, token: Optional[str] = None) -> List[Dict]:
    token = token or os.environ.get("POLYGON_KEY")
    if not token:
        raise RuntimeError("POLYGON_KEY not set in environment")
    if not end:
        end = date.today().isoformat()
    base = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/minute/{start}/{end}"
    params = {
        "adjusted": "true",
        "sort": "asc",
        "limit": "50000",
        "apiKey": token,
    }
    url = base + "?" + urlencode(params)
    out: List[Dict] = []
    # Handle pagination via next_url
    while True:
        payload = http_get_json(url)
        results = payload.get("results") or []
        for r in results:
            ts_utc = iso_utc_from_epoch_ms(int(r.get("t")))
            out.append({
                "ts_utc": ts_utc,
                "open": r.get("o"),
                "high": r.get("h"),
                "low": r.get("l"),
                "close": r.get("c"),
                "volume": r.get("v"),
            })
        next_url = payload.get("next_url")
        if next_url:
            # next_url does not include apiKey in some responses
            if "apiKey=" not in next_url:
                next_url = next_url + ("&" if "?" in next_url else "?") + "apiKey=" + token
            url = next_url
            time.sleep(0.2)  # be nice
            continue
        break
    out.sort(key=lambda x: x["ts_utc"]) 
    return out


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Fetch real data into qedge fixture CSVs")
    p.add_argument("provider", choices=["tiingo", "polygon"], help="Data provider")
    p.add_argument("--symbols", required=True, help="Comma-separated symbols, e.g., SPY,IVV")
    p.add_argument("--start", required=True, help="Start date YYYY-MM-DD")
    p.add_argument("--end", help="End date YYYY-MM-DD (optional)")
    p.add_argument("--out-root", default=str(FIXTURES_ROOT), help="Root directory for fixtures")
    args = p.parse_args(argv)

    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    out_root = Path(args.out_root)

    if args.provider == "tiingo":
        for sym in symbols:
            print(f"[tiingo] {sym} {args.start}..{args.end or ''}")
            rows = fetch_tiingo_daily(sym, start=args.start, end=args.end)
            out_path = out_root / "tiingo" / "eod" / f"{sym}_1d.csv"
            write_csv(rows, out_path)
            print(f"  wrote: {out_path} ({len(rows)} rows)")
    else:
        for sym in symbols:
            print(f"[polygon] {sym} {args.start}..{args.end or ''}")
            rows = fetch_polygon_minute(sym, start=args.start, end=args.end)
            out_path = out_root / "polygon" / "minute" / f"{sym}_1min.csv"
            write_csv(rows, out_path)
            print(f"  wrote: {out_path} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


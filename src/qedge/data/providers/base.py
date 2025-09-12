from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from qedge.utils.io import read_csv_records, parse_ts, ymd_from_ts


@dataclass
class IngestBatch:
    symbol: str
    timeframe: str
    records: List[Dict]


def group_records_by_date(records: Iterable[Dict]) -> List[Tuple[str, List[Dict]]]:
    buckets: Dict[str, List[Dict]] = {}
    for r in records:
        ts = r.get("ts_utc") or r.get("timestamp") or r.get("ts")
        if isinstance(ts, str):
            ts_parsed = parse_ts(ts)
        else:
            ts_parsed = ts
        ymd = ymd_from_ts(ts_parsed)
        buckets.setdefault(ymd, []).append(r)
    return sorted(buckets.items(), key=lambda kv: kv[0])


def load_fixture_csv(path: Path) -> List[Dict]:
    return read_csv_records(path)


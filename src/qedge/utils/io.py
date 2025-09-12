
from __future__ import annotations

"""Lightweight IO helpers for tiny datasets.

These utilities avoid hard dependencies. When PyArrow is available, Parquet is
written; otherwise, JSON Lines is used as a fallback so tests can run without
extra wheels.
"""

from pathlib import Path
from typing import Any, Dict, Iterable, List
import json
from datetime import datetime, date, time


def ensure_dir(path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)


def write_records_parquet_or_jsonl(records: Iterable[Dict[str, Any]], out_path: str | Path) -> str:
    """Write records to Parquet if pyarrow is available; else JSON Lines.

    Returns the actual file path written. If JSON fallback is used, the suffix
    is changed to .jsonl for clarity.
    """
    recs = list(records)
    out = Path(out_path)
    ensure_dir(out)
    try:
        import os as _os
        if _os.environ.get("QEDGE_IO_PREFER_JSONL"):
            raise RuntimeError("force_jsonl")
        import pyarrow as pa  # type: ignore
        import pyarrow.parquet as pq  # type: ignore

        table = pa.Table.from_pylist(recs)
        pq.write_table(table, out)
        return str(out)
    except Exception:
        # Fallback
        if out.suffix.lower() != ".jsonl":
            out = out.with_suffix(".jsonl")
        def _default(o: Any):
            # Support common temporal types; otherwise string-coerce
            if isinstance(o, (datetime, date, time)):
                # Ensure timezone-aware datetimes preserve 'Z' style for UTC when applicable
                try:
                    s = o.isoformat()
                    return s
                except Exception:
                    return str(o)
            return str(o)
        with out.open("w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False, default=_default) + "\n")
        return str(out)


def read_csv_records(path: str | Path) -> List[Dict[str, Any]]:
    import csv
    p = Path(path)
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [dict(row) for row in reader if row]


def read_jsonl_records(path: str | Path) -> List[Dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    out: List[Dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    out.append(obj)
            except Exception:
                # skip malformed lines
                continue
    return out


def read_parquet_records(path: str | Path) -> List[Dict[str, Any]]:
    try:
        import pyarrow.parquet as pq  # type: ignore
        table = pq.read_table(Path(path))
        return [dict(r) for r in table.to_pylist()]
    except Exception:
        return []


def read_records_parquet_or_jsonl(path: str | Path) -> List[Dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    suf = p.suffix.lower()
    if suf == ".jsonl":
        return read_jsonl_records(p)
    if suf == ".parquet":
        recs = read_parquet_records(p)
        if recs:
            return recs
    # Try both if extension is unknown
    recs = read_parquet_records(p)
    if recs:
        return recs
    return read_jsonl_records(p)


def parse_ts(s: str) -> Any:
    from datetime import datetime, timezone
    # Accept both Z-terminated and naive ISO (assume UTC)
    s2 = s.strip()
    if s2.endswith("Z"):
        s2 = s2[:-1]
    try:
        dt = datetime.fromisoformat(s2)
    except Exception:
        # Last-ditch: try parsing typical format
        dt = datetime.strptime(s.strip("Z"), "%Y-%m-%dT%H:%M:%S")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def ymd_from_ts(ts: Any) -> str:
    return ts.date().isoformat()

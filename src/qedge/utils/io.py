
from __future__ import annotations

"""Lightweight IO helpers for tiny datasets.

These utilities avoid hard dependencies. When PyArrow is available, Parquet is
written; otherwise, JSON Lines is used as a fallback so tests can run without
extra wheels.
"""

from pathlib import Path
from typing import Any, Dict, Iterable, List
import json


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
        import pyarrow as pa  # type: ignore
        import pyarrow.parquet as pq  # type: ignore

        table = pa.Table.from_pylist(recs)
        pq.write_table(table, out)
        return str(out)
    except Exception:
        # Fallback
        if out.suffix.lower() != ".jsonl":
            out = out.with_suffix(".jsonl")
        with out.open("w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return str(out)


def read_csv_records(path: str | Path) -> List[Dict[str, Any]]:
    import csv
    p = Path(path)
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [dict(row) for row in reader if row]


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

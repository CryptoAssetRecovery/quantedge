
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from qedge.catalog.registry import table_path
from qedge.features.market import compute_market_features
from qedge.utils.io import write_records_parquet_or_jsonl, read_csv_records, parse_ts, ymd_from_ts, ensure_dir
from qedge.utils.hashing import content_hash_file
from qedge.utils.paths import ca_path
import shutil


def _load_golden_bars_csv(root: Path) -> Dict[Tuple[str, str], List[Dict[str, Any]]]:
    """Load tiny golden bronze market bars from CSV partitions.

    Expected layout under root:
      market_bars/symbol=*/timeframe=*/dt=*/part-*.csv
    """
    out: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    base = root / "market_bars"
    if not base.exists():
        return {}
    for sym_dir in base.glob("symbol=*"):
        sym = sym_dir.name.split("=", 1)[1]
        for tf_dir in sym_dir.glob("timeframe=*"):
            tf = tf_dir.name.split("=", 1)[1]
            for dt_dir in tf_dir.glob("dt=*"):
                for part in dt_dir.glob("part-*.csv"):
                    rows = read_csv_records(part)
                    for r in rows:
                        r = dict(r)
                        r["symbol"] = r.get("symbol", sym)
                        r["timeframe"] = r.get("timeframe", tf)
                        # Normalize ts_utc to datetime
                        if isinstance(r.get("ts_utc"), str):
                            r["ts_utc"] = parse_ts(r["ts_utc"])  # type: ignore
                        # Cast numeric fields if present
                        for k in ("open", "high", "low", "close", "volume"):
                            if k in r and r[k] is not None and r[k] != "":
                                try:
                                    r[k] = float(r[k])
                                except Exception:
                                    pass
                        out[(sym, tf)].append(r)
    # Sort each key by ts_utc
    for k, rows in out.items():
        rows.sort(key=lambda rr: rr.get("ts_utc"))
    return out


def materialize_from_golden(
    *,
    lake_root: str,
    input_root: Path,
    symbols: Iterable[str],
    timeframes: Iterable[str],
    feature_set_id: str | None = None,
) -> List[str]:
    """Compute and write minimal market features to silver from golden bars.

    Returns list of file paths written (may be JSONL fallback if PyArrow missing).
    """
    written: List[str] = []
    by_key = _load_golden_bars_csv(input_root)
    for sym in symbols:
        for tf in timeframes:
            rows = by_key.get((sym, tf), [])
            if not rows:
                continue
            feats = compute_market_features(rows)
            # Bucket by dt
            buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for r in feats:
                ts = r.get("ts_utc")
                try:
                    dt = ymd_from_ts(ts)
                except Exception:
                    dt = str(ts)[:10]
                buckets[dt].append(
                    {
                        # minimal output columns for features_market
                        "symbol": r.get("symbol"),
                        "timeframe": r.get("timeframe"),
                        "ts_utc": r.get("ts_utc"),
                        "ret_1": r.get("ret_1"),
                        "ret_5": r.get("ret_5"),
                        "rv_20": r.get("rv_20"),
                        "dd_60": r.get("dd_60"),
                        "z_20": r.get("z_20"),
                        "feature_set_id": feature_set_id,
                    }
                )
            for dt, recs in buckets.items():
                tgt_dir = table_path(
                    lake_root,
                    "silver",
                    "features_market",
                    {"symbol": sym, "timeframe": tf, "dt": dt},
                )
                out_path = Path(tgt_dir) / "part-0000.parquet"
                actual_path = write_records_parquet_or_jsonl(recs, out_path)
                written.append(actual_path)

                # Compute content hash and write content-addressed copy
                try:
                    h = content_hash_file(actual_path)
                    ca_root = table_path(lake_root, "silver", "features_market") + "/_content"
                    # Derive extension from the actual file written
                    ext = Path(actual_path).suffix.lstrip(".") or "parquet"
                    ca_target = ca_path(ca_root, h, leaf_name="features", ext=ext)
                    ensure_dir(ca_target)
                    shutil.copyfile(actual_path, ca_target)
                except Exception:
                    # Non-fatal: CA copy is best-effort in this scaffold
                    pass
    return written

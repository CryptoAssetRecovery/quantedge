from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from qedge.utils.io import read_records_parquet_or_jsonl, write_records_parquet_or_jsonl
from qedge.utils.hashing import content_hash_file
from qedge.utils.paths import ca_path
from qedge.utils.io import ensure_dir


def aggregate_day(lake_root: str, day: str) -> List[str]:
    """Aggregate fills across routers into a day summary.

    Returns list of content-addressed target paths written.
    """
    routers = ("ibkr", "fcm")
    summary_rows: List[Dict[str, Any]] = []
    for r in routers:
        base = Path(lake_root) / "gold" / "execution" / f"day={day}" / f"router={r}"
        fills_path_pq = base / "fills.parquet"
        fills_path_jsonl = base / "fills.jsonl"
        is_path_pq = base / "is_slippage.parquet"
        is_path_jsonl = base / "is_slippage.jsonl"
        recs: List[Dict[str, Any]] = []
        if fills_path_pq.exists():
            recs = read_records_parquet_or_jsonl(fills_path_pq)
        elif fills_path_jsonl.exists():
            recs = read_records_parquet_or_jsonl(fills_path_jsonl)
        if not recs:
            continue
        # Load IS/slippage metrics and map by order_id
        is_rows: List[Dict[str, Any]] = []
        if is_path_pq.exists():
            is_rows = read_records_parquet_or_jsonl(is_path_pq)
        elif is_path_jsonl.exists():
            is_rows = read_records_parquet_or_jsonl(is_path_jsonl)
        is_by_order: Dict[str, Dict[str, Any]] = {}
        for x in is_rows:
            oid = str(x.get("order_id")) if x.get("order_id") is not None else ""
            if oid:
                is_by_order[oid] = x

        by_key: Dict[tuple, Dict[str, Any]] = {}
        for f in recs:
            key = (f.get("edge_id"), f.get("symbol"))
            agg = by_key.setdefault(
                key,
                {
                    "filled_qty": 0.0,
                    "fees_usd": 0.0,
                    "n_fills": 0,
                    "pnl_mark_usd": 0.0,
                    "sum_is_bps": 0.0,
                    "sum_slip_bps": 0.0,
                    "n_is": 0,
                },
            )
            agg["filled_qty"] += float(f.get("qty", 0.0))
            agg["fees_usd"] += float(f.get("fees_usd", 0.0))
            agg["n_fills"] += 1
            # P&L proxy: mark to decision_ref_px if available
            oid = str(f.get("order_id")) if f.get("order_id") is not None else ""
            info = is_by_order.get(oid)
            if info is not None:
                try:
                    fill_px = float(f.get("fill_price", 0.0))
                    mark_px = float(info.get("decision_ref_px", fill_px))
                    qty = float(f.get("qty", 0.0))
                    agg["pnl_mark_usd"] += (mark_px - fill_px) * qty
                    # accumulate IS/slippage averages
                    agg["sum_is_bps"] += float(info.get("is_bps", 0.0))
                    agg["sum_slip_bps"] += float(info.get("slippage_bps", 0.0))
                    agg["n_is"] += 1
                except Exception:
                    pass
        for (edge_id, symbol), agg in by_key.items():
            summary_rows.append(
                {
                    "date": day,
                    "router": r,
                    "edge_id": edge_id,
                    "symbol": symbol,
                    "filled_qty": agg["filled_qty"],
                    "fees_usd": agg["fees_usd"],
                    "pnl_mark_usd": agg.get("pnl_mark_usd", 0.0),
                    "pnl_net_usd": agg.get("pnl_mark_usd", 0.0) - agg["fees_usd"],
                    "n_fills": agg["n_fills"],
                    "avg_is_bps": (agg["sum_is_bps"] / agg["n_is"]) if agg.get("n_is", 0) else None,
                    "avg_slippage_bps": (agg["sum_slip_bps"] / agg["n_is"]) if agg.get("n_is", 0) else None,
                }
            )
    written: List[str] = []
    if summary_rows:
        out_dir = Path(lake_root) / "gold" / "execution" / f"day={day}"
        p_sum = write_records_parquet_or_jsonl(summary_rows, out_dir / "day_summary.parquet")
        try:
            h = content_hash_file(p_sum)
            ca_root = Path(lake_root) / "gold" / "execution" / "_content"
            ext = Path(p_sum).suffix.lstrip(".") or "parquet"
            ca_tgt = ca_path(str(ca_root), h, leaf_name="day_summary", ext=ext)
            ensure_dir(ca_tgt)
            import shutil

            shutil.copyfile(p_sum, ca_tgt)
            written.append(ca_tgt)
        except Exception:
            pass
    return written

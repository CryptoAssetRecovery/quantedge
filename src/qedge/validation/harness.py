from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from qedge.utils.io import ensure_dir, read_records_parquet_or_jsonl, write_records_parquet_or_jsonl
from qedge.validation.cv.split import cpcv_splits


@dataclass
class FoldMetrics:
    fold_id: int
    test_blocks: Tuple[int, ...]
    train_count: int
    test_count: int
    pos_rate: float
    neg_rate: float
    dsr_prob: float
    spa_p: float
    dm_p: float


def _load_labels(lake_root: Path, edge_id: str) -> List[Dict[str, Any]]:
    base = lake_root / "gold" / edge_id
    # Prefer single-file labels
    for name in ("labels.parquet", "labels.jsonl"):
        p = base / name
        if p.exists():
            recs = read_records_parquet_or_jsonl(p)
            if recs:
                return recs
    # Fallback: try partitioned layout under gold/<edge>/labels/**/part-*
    part_root = base / "labels"
    if part_root.exists():
        all_recs: List[Dict[str, Any]] = []
        for part in sorted(part_root.rglob("part-*")):
            all_recs.extend(read_records_parquet_or_jsonl(part))
        if all_recs:
            # best-effort sort by ts
            all_recs.sort(key=lambda r: str(r.get("ts_utc")))
            return all_recs
    return []


def run_validation(
    *,
    lake_root: str | Path,
    edge_id: str,
    cv: str = "cpcv",
    folds: int = 6,
    purge: int = 20,
    embargo: int = 5,
    dsr_sr0: float = 0.0,
    spa_reps: int = 200,
    spa_block: int = 8,
    dm_lag: int | None = None,
) -> Dict[str, Any]:
    """Execute a minimal validation run and persist per-fold metrics.

    This is an incremental scaffold for M22 focusing on the CPCV iterator and
    writing simple per-fold metrics (counts, label rates). Statistical tests and
    MLflow/reporting will follow in later checkpoints.
    """
    root = Path(lake_root)
    labels = _load_labels(root, edge_id)
    n = len(labels)
    if n == 0:
        return {
            "edge_id": edge_id,
            "folds_requested": folds,
            "cv": cv,
            "note": "no_labels_found",
        }
    # Prepare outputs directory
    out_dir = root / "gold" / edge_id / "validation"
    ensure_dir(out_dir / "_placeholder")
    # Build a simple label vector for metrics
    y = [int(x.get("label", 0) or 0) for x in labels]
    # Prefer explicit returns if provided; else derive a crude proxy from labels
    returns = []
    if any("ret" in r for r in labels):
        for r in labels:
            try:
                returns.append(float(r.get("ret", 0.0)))
            except Exception:
                returns.append(0.0)
    else:
        # Map labels to +/-1 or 0 to synthesize a toy return stream for scaffolding
        for lab in y:
            returns.append(1.0 if lab > 0 else (-1.0 if lab < 0 else 0.0))
    written: List[str] = []
    if cv == "cpcv":
        for fold in cpcv_splits(n, folds, purge=purge, embargo=embargo, n_test_blocks=1):
            test_idx = fold.test_idx
            train_idx = fold.train_idx
            if not test_idx:
                continue
            tc = len(test_idx)
            trc = len(train_idx)
            y_test = [y[i] for i in test_idx]
            r_test = [returns[i] for i in test_idx]
            pos = sum(1 for v in y_test if v > 0)
            neg = sum(1 for v in y_test if v < 0)
            # Minimal metrics
            try:
                from qedge.validation.stats import psr_probability, spa_p_value, dm_p_value

                dsr_prob = psr_probability(r_test, sr0=float(dsr_sr0), n_trials=1)
                spa_p = spa_p_value(
                    r_test,
                    baseline=[0.0] * len(r_test),
                    reps=max(10, int(spa_reps)),
                    block_size=max(1, int(spa_block)),
                    seed=42,
                )
                # DM on losses (negative returns as loss proxy)
                dm_p = dm_p_value([-x for x in r_test], [0.0] * len(r_test), lag=dm_lag)
            except Exception:
                dsr_prob, spa_p, dm_p = 0.0, 1.0, 1.0
            m = FoldMetrics(
                fold_id=fold.fold_id,
                test_blocks=fold.test_blocks,
                train_count=trc,
                test_count=tc,
                pos_rate=(pos / tc) if tc else 0.0,
                neg_rate=(neg / tc) if tc else 0.0,
                dsr_prob=dsr_prob,
                spa_p=spa_p,
                dm_p=dm_p,
            )
            out_path = out_dir / f"fold={fold.fold_id:03d}.parquet"
            write_records_parquet_or_jsonl([asdict(m)], out_path)
            written.append(str(out_path))
            # Write fold test returns as a simple series for plotting
            ret_recs: List[Dict[str, Any]] = []
            for pos_k, i in enumerate(test_idx):
                rec: Dict[str, Any] = {
                    "fold_id": fold.fold_id,
                    "i": int(i),
                    "ret": float(returns[i] if i < len(returns) else 0.0),
                    "label": int(y[i] if i < len(y) else 0),
                }
                # Best-effort timestamp if present in labels
                try:
                    ts = labels[i].get("ts_utc")
                    if ts is not None:
                        rec["ts_utc"] = str(ts)
                except Exception:
                    pass
                ret_recs.append(rec)
            out_series = out_dir / f"fold={fold.fold_id:03d}-returns.parquet"
            write_records_parquet_or_jsonl(ret_recs, out_series)
            written.append(str(out_series))
    else:
        # Placeholder for rolling CV
        # For now, treat as cpcv with 1 test block
        for fold in cpcv_splits(n, folds, purge=purge, embargo=embargo, n_test_blocks=1):
            tc = len(fold.test_idx)
            trc = len(fold.train_idx)
            m = FoldMetrics(
                fold_id=fold.fold_id,
                test_blocks=fold.test_blocks,
                train_count=trc,
                test_count=tc,
                pos_rate=0.0,
                neg_rate=0.0,
                dsr_prob=0.0,
                spa_p=1.0,
                dm_p=1.0,
            )
            out_path = out_dir / f"fold={fold.fold_id:03d}.parquet"
            write_records_parquet_or_jsonl([asdict(m)], out_path)
            written.append(str(out_path))
    return {
        "edge_id": edge_id,
        "cv": cv,
        "folds_requested": folds,
        "labels": n,
        "written": written,
        "out_dir": str(out_dir),
    }


__all__ = [
    "run_validation",
]

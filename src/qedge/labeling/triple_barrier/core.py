from __future__ import annotations

from dataclasses import dataclass
from math import log, exp, isfinite
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from qedge.utils.io import (
    ensure_dir,
    write_records_parquet_or_jsonl,
    read_records_parquet_or_jsonl,
    read_jsonl_records,
    read_parquet_records,
)
from qedge.utils.hashing import content_hash_file
from qedge.utils.paths import ca_path


@dataclass
class LabelRecord:
    symbol: Optional[str]
    timeframe: Optional[str]
    ts_utc: Optional[str]
    label: int  # +1, 0, -1
    pt_price: float
    sl_price: float
    exit_ts_utc: Optional[str]
    outcome: str  # "pt" | "sl" | "timeout"


def _rolling_std(x: Sequence[float]) -> float:
    n = len(x)
    if n == 0:
        return float("nan")
    mu = sum(x) / n
    var = sum((xi - mu) * (xi - mu) for xi in x) / n
    return var ** 0.5


def _log_returns(prices: Sequence[float]) -> List[float]:
    r: List[float] = [0.0]
    for i in range(1, len(prices)):
        p0, p1 = prices[i - 1], prices[i]
        try:
            r.append(log(p1 / p0))
        except Exception:
            r.append(0.0)
    return r


def _ewma_sigma(returns: Sequence[float], span: int) -> List[float]:
    """EWMA standard deviation of returns with simple recursive estimator."""
    n = len(returns)
    if n == 0:
        return []
    alpha = 2.0 / (float(span) + 1.0) if span and span > 1 else 1.0
    mu = 0.0
    var = 0.0
    sigmas: List[float] = [float("nan")] * n
    for i in range(n):
        r = float(returns[i])
        prev_mu = mu
        mu = alpha * r + (1.0 - alpha) * mu
        var = alpha * (r - prev_mu) * (r - prev_mu) + (1.0 - alpha) * var
        sigmas[i] = var ** 0.5
    return sigmas


def compute_triple_barrier(
    *,
    prices: Sequence[float],
    ts_utc: Optional[Sequence[str]] = None,
    symbol: Optional[str] = None,
    timeframe: Optional[str] = None,
    vol_horizon: int = 20,
    pt_mult: float = 1.5,
    sl_mult: float = 1.0,
    max_hold: int = 40,
    highs: Optional[Sequence[float]] = None,
    lows: Optional[Sequence[float]] = None,
    use_intrabar: bool = False,
    tie_policy: str = "pt",
    vol_estimator: str = "std",
    ewma_span: int = 20,
) -> List[LabelRecord]:
    """Compute triple-barrier labels on a price series.

    - Volatility estimate: rolling std dev of log returns over `vol_horizon`.
    - Barriers are in return space: pt = pt_mult * sigma, sl = -sl_mult * sigma.
    - Outcome is the first barrier touched within `max_hold` bars, else timeout.
    - Uses close-to-close only (no high/low); acceptable for unit scaffolds.
    """
    n = len(prices)
    if n == 0:
        return []
    if vol_horizon <= 0 or pt_mult <= 0 or sl_mult <= 0 or max_hold <= 0:
        raise ValueError("Invalid parameters: horizons/multipliers must be > 0")
    # Precompute log returns and cumulative sums for fast window sums
    lr = _log_returns(prices)
    # Rolling sigma of returns ending at i (inclusive)
    sigmas: List[float] = [float("nan")] * n
    if vol_estimator == "ewma":
        sigmas = _ewma_sigma(lr, max(2, int(ewma_span)))
    else:
        for i in range(1, n):
            start = max(1, i - vol_horizon + 1)
            window = lr[start : i + 1]
            s = _rolling_std(window)
            sigmas[i] = s
    # Compute labels per starting index i
    out: List[LabelRecord] = []
    for i in range(n):
        s = sigmas[i]
        # If no volatility yet, allow intrabar evaluation to proceed (tie policy may apply)
        if not isfinite(s) or (s <= 0 and not use_intrabar):
            # Not enough history for non-intrabar path → skip
            continue
        p0 = prices[i]
        pt_r = pt_mult * s
        sl_r = -sl_mult * s
        # convert to price levels (for audit)
        pt_p = p0 * exp(pt_r)
        sl_p = p0 * exp(sl_r)
        # walk forward up to max_hold or end of series
        j_end = min(n - 1, i + max_hold)
        label = 0
        outcome = "timeout"
        exit_j = j_end
        # When intrabar is enabled, evaluate the current bar first (j == i).
        # Otherwise, start at the next bar.
        j_start = i if use_intrabar else i + 1
        for j in range(j_start, j_end + 1):
            if use_intrabar and highs is not None and lows is not None:
                try:
                    hi = float(highs[j])
                except Exception:
                    hi = float("nan")
                try:
                    lo = float(lows[j])
                except Exception:
                    lo = float("nan")
                crossed_pt = hi == hi and hi >= pt_p
                crossed_sl = lo == lo and lo <= sl_p
                if crossed_pt or crossed_sl:
                    if crossed_pt and crossed_sl:
                        if tie_policy == "pt":
                            label, outcome, exit_j = 1, "pt", j
                        elif tie_policy == "sl":
                            label, outcome, exit_j = -1, "sl", j
                        else:
                            label, outcome, exit_j = 0, "timeout", j
                    elif crossed_pt:
                        label, outcome, exit_j = 1, "pt", j
                    else:
                        label, outcome, exit_j = -1, "sl", j
                    break
            # close-only path
            r_tot = 0.0
            for k in range(i + 1, j + 1):
                r_tot += lr[k]
            if r_tot >= pt_r:
                label, outcome, exit_j = 1, "pt", j
                break
            if r_tot <= sl_r:
                label, outcome, exit_j = -1, "sl", j
                break
        out.append(
            LabelRecord(
                symbol=symbol,
                timeframe=timeframe,
                ts_utc=(ts_utc[i] if ts_utc and i < len(ts_utc) else None),
                label=label,
                pt_price=pt_p,
                sl_price=sl_p,
                exit_ts_utc=(ts_utc[exit_j] if ts_utc and exit_j < len(ts_utc) else None),
                outcome=outcome,
            )
        )
    return out


def write_labels(
    records: Iterable[LabelRecord],
    *,
    lake_root: str | Path,
    edge_id: str,
    mode: str = "single",  # single|partitioned|both
) -> str:
    """Write labels to gold/<edge_id>/labels.parquet (JSONL fallback).

    Also writes a content-addressed copy under gold/<edge_id>/_content.
    Returns the concrete file path written.
    """
    from collections import defaultdict

    # Normalize rows
    normalized: List[Dict[str, Any]] = []
    for r in records:
        normalized.append(
            {
                "symbol": r.symbol,
                "timeframe": r.timeframe,
                "ts_utc": r.ts_utc,
                "label": r.label,
                "pt_price": r.pt_price,
                "sl_price": r.sl_price,
                "exit_ts_utc": r.exit_ts_utc,
                "outcome": r.outcome,
            }
        )
    gold_root = Path(lake_root) / "gold" / edge_id

    def _write_single(rows: List[Dict[str, Any]]) -> str:
        target = gold_root / "labels.parquet"
        ensure_dir(target)
        actual = write_records_parquet_or_jsonl(rows, target)
        try:
            h = content_hash_file(actual)
            ca_root = gold_root / "_content"
            ext = Path(actual).suffix.lstrip(".") or "parquet"
            ca_target = ca_path(str(ca_root), h, leaf_name="labels", ext=ext)
            ensure_dir(ca_target)
            import shutil

            shutil.copyfile(actual, ca_target)
        except Exception:
            pass
        return actual

    def _write_partitioned(rows: List[Dict[str, Any]]) -> str:
        groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
        for r in rows:
            sym = str(r.get("symbol"))
            tf = str(r.get("timeframe"))
            ts = str(r.get("ts_utc"))
            dt = ts[:10]
            groups[(sym, tf, dt)].append(r)
        root = gold_root / "labels"
        written_any = False
        for (sym, tf, dt), recs in groups.items():
            target_dir = root / f"symbol={sym}" / f"timeframe={tf}" / f"dt={dt}"
            target = target_dir / "part-0000.parquet"
            ensure_dir(target)
            actual = write_records_parquet_or_jsonl(recs, target)
            written_any = True
            try:
                h = content_hash_file(actual)
                ca_root = gold_root / "_content"
                ext = Path(actual).suffix.lstrip(".") or "parquet"
                ca_target = ca_path(str(ca_root), h, leaf_name="labels", ext=ext)
                ensure_dir(ca_target)
                import shutil

                shutil.copyfile(actual, ca_target)
            except Exception:
                pass
        return str(root if written_any else root)

    if mode == "single":
        return _write_single(normalized)
    elif mode == "partitioned":
        return _write_partitioned(normalized)
    elif mode == "both":
        single_path = _write_single(normalized)
        _ = _write_partitioned(normalized)
        return single_path
    else:
        # Fallback to single
        return _write_single(normalized)


def label_from_golden(
    *,
    lake_root: str | Path,
    input_root: Path,
    symbol: str = "SPY",
    timeframe: str = "1d",
    vol_horizon: int = 20,
    pt_mult: float = 1.5,
    sl_mult: float = 1.0,
    max_hold: int = 40,
    edge_id: str = "e1",
    use_intrabar: bool = False,
    tie_policy: str = "pt",
    vol_estimator: str = "std",
    ewma_span: int = 20,
    output_layout: str = "single",
) -> str:
    """Convenience: load tiny golden bars and write labels for an edge.

    Returns the file path written.
    """
    # Local import to avoid tight coupling to miners module internals
    from qedge.miners.motif.cpu import _load_bars_from_golden  # type: ignore

    rows = _load_bars_from_golden(Path(input_root), symbol, timeframe)
    if not rows:
        return ""
    ts: List[str] = []
    px: List[float] = []
    highs: List[float] = []
    lows: List[float] = []
    for r in rows:
        ts.append(str(r.get("ts_utc")))
        try:
            px.append(float(r.get("close")))
        except Exception:
            px.append(float("nan"))
        try:
            highs.append(float(r.get("high")))
        except Exception:
            highs.append(float("nan"))
        try:
            lows.append(float(r.get("low")))
        except Exception:
            lows.append(float("nan"))
    recs = compute_triple_barrier(
        prices=px,
        ts_utc=ts,
        symbol=symbol,
        timeframe=timeframe,
        vol_horizon=vol_horizon,
        pt_mult=pt_mult,
        sl_mult=sl_mult,
        max_hold=max_hold,
        highs=highs if use_intrabar else None,
        lows=lows if use_intrabar else None,
        use_intrabar=use_intrabar,
        tie_policy=tie_policy,
        vol_estimator=vol_estimator,
        ewma_span=ewma_span,
    )
    if not recs:
        return ""
    return write_labels(recs, lake_root=lake_root, edge_id=edge_id, mode=output_layout)


def _load_lake_bars(lake_root: Path, symbol: str, timeframe: str) -> List[Dict[str, Any]]:
    """Load bronze market bars from the data lake (parquet or jsonl).

    Layout: <lake_root>/bronze/market_bars/symbol=SYMBOL/timeframe=TF/dt=*/part-*
    """
    base = lake_root / "bronze" / "market_bars" / f"symbol={symbol}" / f"timeframe={timeframe}"
    rows: List[Dict[str, Any]] = []
    if not base.exists():
        return rows
    for dt_dir in sorted(base.glob("dt=*")):
        for part in sorted(dt_dir.glob("part-*")):
            recs = read_records_parquet_or_jsonl(part)
            rows.extend(recs)
    # best-effort sort by ts_utc
    rows.sort(key=lambda r: str(r.get("ts_utc")))
    return rows


def label_from_lake_bronze(
    *,
    lake_root: str | Path,
    symbol: str,
    timeframe: str,
    vol_horizon: int = 20,
    pt_mult: float = 1.5,
    sl_mult: float = 1.0,
    max_hold: int = 40,
    edge_id: str,
    use_intrabar: bool = False,
    tie_policy: str = "pt",
    vol_estimator: str = "std",
    ewma_span: int = 20,
    output_layout: str = "single",
) -> str:
    """Compute labels from bronze bars in the lake; write under gold/<edge_id>/labels.*"""
    rows = _load_lake_bars(Path(lake_root), symbol, timeframe)
    if not rows:
        return ""
    ts: List[str] = []
    px: List[float] = []
    highs: List[float] = []
    lows: List[float] = []
    for r in rows:
        ts.append(str(r.get("ts_utc")))
        try:
            px.append(float(r.get("close")))
        except Exception:
            px.append(float("nan"))
        try:
            highs.append(float(r.get("high")))
        except Exception:
            highs.append(float("nan"))
        try:
            lows.append(float(r.get("low")))
        except Exception:
            lows.append(float("nan"))
    recs = compute_triple_barrier(
        prices=px,
        ts_utc=ts,
        symbol=symbol,
        timeframe=timeframe,
        vol_horizon=vol_horizon,
        pt_mult=pt_mult,
        sl_mult=sl_mult,
        max_hold=max_hold,
        highs=highs if use_intrabar else None,
        lows=lows if use_intrabar else None,
        use_intrabar=use_intrabar,
        tie_policy=tie_policy,
        vol_estimator=vol_estimator,
        ewma_span=ewma_span,
    )
    if not recs:
        return ""
    return write_labels(recs, lake_root=lake_root, edge_id=edge_id, mode=output_layout)


def label_records_from_lake_pair(
    *,
    lake_root: str | Path,
    symbol: str,
    timeframe: str,
    vol_horizon: int,
    pt_mult: float,
    sl_mult: float,
    max_hold: int,
    use_intrabar: bool,
    tie_policy: str,
    vol_estimator: str,
    ewma_span: int,
) -> List[LabelRecord]:
    rows = _load_lake_bars(Path(lake_root), symbol, timeframe)
    if not rows:
        return []
    ts: List[str] = []
    px: List[float] = []
    highs: List[float] = []
    lows: List[float] = []
    for r in rows:
        ts.append(str(r.get("ts_utc")))
        try:
            px.append(float(r.get("close")))
        except Exception:
            px.append(float("nan"))
        try:
            highs.append(float(r.get("high")))
        except Exception:
            highs.append(float("nan"))
        try:
            lows.append(float(r.get("low")))
        except Exception:
            lows.append(float("nan"))
    return compute_triple_barrier(
        prices=px,
        ts_utc=ts,
        symbol=symbol,
        timeframe=timeframe,
        vol_horizon=vol_horizon,
        pt_mult=pt_mult,
        sl_mult=sl_mult,
        max_hold=max_hold,
        highs=highs if use_intrabar else None,
        lows=lows if use_intrabar else None,
        use_intrabar=use_intrabar,
        tie_policy=tie_policy,
        vol_estimator=vol_estimator,
        ewma_span=ewma_span,
    )


def label_from_lake_bronze_multi(
    *,
    lake_root: str | Path,
    pairs: Iterable[Tuple[str, str]],
    vol_horizon: int,
    pt_mult: float,
    sl_mult: float,
    max_hold: int,
    use_intrabar: bool,
    tie_policy: str,
    vol_estimator: str,
    ewma_span: int,
    edge_id: str,
    output_layout: str = "single",
) -> str:
    """Compute labels from multiple (symbol,timeframe) pairs and write one labels file."""
    all_records: List[LabelRecord] = []
    for sym, tf in pairs:
        recs = label_records_from_lake_pair(
            lake_root=lake_root,
            symbol=sym,
            timeframe=tf,
            vol_horizon=vol_horizon,
            pt_mult=pt_mult,
            sl_mult=sl_mult,
            max_hold=max_hold,
            use_intrabar=use_intrabar,
            tie_policy=tie_policy,
            vol_estimator=vol_estimator,
            ewma_span=ewma_span,
        )
        if recs:
            all_records.extend(recs)
    if not all_records:
        return ""
    return write_labels(all_records, lake_root=lake_root, edge_id=edge_id, mode=output_layout)


def validate_labels_schema(path: str | Path) -> Tuple[bool, Dict[str, Any]]:
    """Lightweight schema validation for labels table.

    Checks required columns exist and types are sane; outcome in {pt, sl, timeout}.
    Returns (ok, summary) where summary includes counts and basic stats.
    """
    p = Path(path)
    recs: List[Dict[str, Any]] = []
    if p.suffix.lower() == ".jsonl":
        recs = read_jsonl_records(p)
    elif p.suffix.lower() == ".parquet":
        recs = read_parquet_records(p)
    else:
        recs = read_records_parquet_or_jsonl(p)
    required = ["symbol", "timeframe", "ts_utc", "label", "pt_price", "sl_price", "exit_ts_utc", "outcome"]
    if not recs:
        return False, {"error": "no_records", "path": str(p)}
    missing_cols = [c for c in required if c not in recs[0]]
    if missing_cols:
        return False, {"error": "missing_columns", "missing": missing_cols}
    allowed_outcomes = {"pt", "sl", "timeout"}
    n = len(recs)
    bad_outcomes = 0
    bad_labels = 0
    for r in recs:
        if str(r.get("outcome")) not in allowed_outcomes:
            bad_outcomes += 1
        try:
            int(r.get("label"))
        except Exception:
            bad_labels += 1
    ok = (bad_outcomes == 0 and bad_labels == 0)
    return ok, {"count": n, "bad_outcomes": bad_outcomes, "bad_labels": bad_labels}

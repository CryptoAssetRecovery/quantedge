from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
import os
import random

from qedge.utils.io import ensure_dir, write_records_parquet_or_jsonl, read_csv_records
from qedge.utils.hashing import content_hash_file
from qedge.utils.paths import ca_path


@dataclass
class MotifPair:
    i: int
    j: int
    dist: float


def _load_bars_from_golden(root: Path, symbol: str, timeframe: str) -> List[Dict[str, Any]]:
    base = Path(root) / "market_bars" / f"symbol={symbol}" / f"timeframe={timeframe}"
    out: List[Dict[str, Any]] = []
    if not base.exists():
        return out
    for dt_dir in sorted(base.glob("dt=*")):
        for part in sorted(dt_dir.glob("part-*.csv")):
            rows = read_csv_records(part)
            out.extend(rows)
    # sort by ts_utc
    def _parse_ts(v: Any) -> str:
        return str(v)
    out.sort(key=lambda r: _parse_ts(r.get("ts_utc")))
    return out


def _zscore_window(x: List[float]) -> List[float]:
    n = len(x)
    if n == 0:
        return []
    mu = sum(x) / n
    var = sum((xi - mu) * (xi - mu) for xi in x) / n
    std = var ** 0.5
    if std == 0:
        return [0.0 for _ in x]
    return [(xi - mu) / std for xi in x]


def _pairwise_dist(a: List[float], b: List[float]) -> float:
    return sum((ai - bi) * (ai - bi) for ai, bi in zip(a, b)) ** 0.5


def _matrix_profile_naive(x: List[float], m: int, *, exclusion: int | None = None) -> Tuple[List[float], List[int]]:
    """Compute a naive z-normalized matrix profile for 1D series.

    Returns (profile, nn_index) for starting indices 0..N-m.
    """
    n = len(x)
    if m <= 1 or m > n:
        return [], []
    k = n - m + 1
    # precompute normalized windows
    W: List[List[float]] = []
    for i in range(k):
        w = _zscore_window(x[i : i + m])
        W.append(w)
    excl = exclusion if exclusion is not None else max(1, m // 2)
    prof = [float("inf")] * k
    nn = [-1] * k
    for i in range(k):
        best = float("inf")
        bestj = -1
        wi = W[i]
        for j in range(k):
            if i == j or abs(i - j) < excl:
                continue
            d = _pairwise_dist(wi, W[j])
            if d < best:
                best, bestj = d, j
        prof[i] = best
        nn[i] = bestj
    return prof, nn


def _matrix_profile_pair_naive(
    xa: List[float], xb: List[float], m: int, *, exclusion: int | None = None
) -> Tuple[List[float], List[int]]:
    """Naive pair matrix profile over concatenated z-normalized windows.

    Distance(i,j) = sqrt(||Za[i]-Za[j]||^2 + ||Zb[i]-Zb[j]||^2)
    """
    n = min(len(xa), len(xb))
    if m <= 1 or m > n:
        return [], []
    k = n - m + 1
    Wa: List[List[float]] = []
    Wb: List[List[float]] = []
    for i in range(k):
        Wa.append(_zscore_window(xa[i : i + m]))
        Wb.append(_zscore_window(xb[i : i + m]))
    excl = exclusion if exclusion is not None else max(1, m // 2)
    prof = [float("inf")] * k
    nn = [-1] * k
    for i in range(k):
        best = float("inf")
        bestj = -1
        wai, wbi = Wa[i], Wb[i]
        for j in range(k):
            if i == j or abs(i - j) < excl:
                continue
            da = _pairwise_dist(wai, Wa[j])
            db = _pairwise_dist(wbi, Wb[j])
            d = (da * da + db * db) ** 0.5
            if d < best:
                best, bestj = d, j
        prof[i] = best
        nn[i] = bestj
    return prof, nn


def _extract_motifs(prof: List[float], nn: List[int], m: int, *, max_pairs: int = 3) -> List[MotifPair]:
    k = len(prof)
    order = sorted(range(k), key=lambda i: prof[i])
    used = [False] * (k + m)
    motifs: List[MotifPair] = []
    for i in order:
        j = nn[i]
        if j < 0:
            continue
        # Check overlap exclusion
        if any(used[ii] for ii in range(i, i + m)):
            continue
        if any(used[jj] for jj in range(j, j + m)):
            continue
        motifs.append(MotifPair(i=i, j=j, dist=prof[i]))
        for ii in range(i, i + m):
            used[ii] = True
        for jj in range(j, j + m):
            used[jj] = True
        if len(motifs) >= max_pairs:
            break
    return motifs


def _surrogate_pvalue(x: List[float], m: int, *, observed: float, surrogates: int, seed: int | None = None) -> float:
    if surrogates <= 0:
        return 1.0
    rng = random.Random(seed)
    count = 0
    for _ in range(surrogates):
        xs = list(x)
        rng.shuffle(xs)
        prof_s, _ = _matrix_profile_naive(xs, m)
        if not prof_s:
            continue
        dmin_s = min(prof_s)
        if dmin_s <= observed:
            count += 1
    return count / max(1, surrogates)


def _surrogate_pvalue_pair(
    xa: List[float],
    xb: List[float],
    m: int,
    *,
    observed: float,
    surrogates: int,
    seed: int | None = None,
    mode: str = "shuffle",
) -> float:
    """Estimate p-value for pair motifs under various nulls.

    - shuffle: independently permute xa and xb (destroys serial dependence)
    - lag: circularly rotate xb by a random lag ≥ m and ≤ n-m (preserves autocorr, breaks synchrony)
    - block: block-permute with block length ~ 2*m to 5*m (preserves local structure)
    Uses a pseudocount: (count+1)/(surrogates+1) to avoid hard zeros.
    """
    if surrogates <= 0:
        return 1.0
    rng = random.Random(seed)
    n = min(len(xa), len(xb))
    if n <= m:
        return 1.0
    count = 0
    for _ in range(surrogates):
        if mode == "lag":
            # choose lag to be at least m and at most n-m to avoid trivial overlaps
            lag = rng.randint(m, max(m, n - m)) if n - m >= m else rng.randint(1, n - 1)
            yb = xb[-lag:] + xb[:-lag]
            ya = xa
        elif mode == "block":
            # choose block size between 2*m and min(5*m, n)
            bmin = max(2 * m, 4)
            bmax = max(bmin, min(5 * m, n))
            b = rng.randint(bmin, bmax) if bmax > bmin else bmin
            # split into blocks and permute order
            blocks_a = [xa[i : i + b] for i in range(0, n, b)]
            blocks_b = [xb[i : i + b] for i in range(0, n, b)]
            order = list(range(len(blocks_a)))
            rng.shuffle(order)
            ya = [v for idx in order for v in blocks_a[idx]]
            yb = [v for idx in order for v in blocks_b[idx]]
            # trim to n
            ya = ya[:n]
            yb = yb[:n]
        else:  # shuffle
            ya = list(xa)
            yb = list(xb)
            rng.shuffle(ya)
            rng.shuffle(yb)
        prof_s, _ = _matrix_profile_pair_naive(ya, yb, m)
        if not prof_s:
            continue
        dmin_s = min(prof_s)
        if dmin_s <= observed:
            count += 1
    return (count + 1) / (surrogates + 1)


def mine_motif_from_golden(
    *,
    lake_root: str,
    input_root: Path,
    symbol: str,
    timeframe: str,
    windows: Iterable[int],
    detrend: str = "none",
    surrogates: int = 0,
    seed: int | None = None,
) -> List[str]:
    """Mine motifs from tiny golden bars and write cohorts under gold/.

    Returns list of file paths written (JSONL fallback if pyarrow missing).
    """
    rows = _load_bars_from_golden(input_root, symbol, timeframe)
    if not rows:
        return []
    # Build close series and timestamps
    ts: List[str] = []
    x: List[float] = []
    for r in rows:
        try:
            c = float(r.get("close"))
        except Exception:
            continue
        x.append(c)
        ts.append(str(r.get("ts_utc")))

    if detrend == "zscore":
        x = _zscore_window(x)
    # 'hp' detrend not implemented in scaffold

    written: List[str] = []
    for m in windows:
        prof, nn = _matrix_profile_naive(x, m)
        if not prof:
            continue
        motifs = _extract_motifs(prof, nn, m, max_pairs=3)
        d_obs = min(prof) if prof else float("inf")
        pval = _surrogate_pvalue(x, m, observed=d_obs, surrogates=surrogates, seed=seed)
        record = {
            "symbol": symbol,
            "timeframe": timeframe,
            "window": m,
            "n": len(x),
            "p_value": pval,
            "significant": bool(pval < 0.1),
            "motifs": [
                {
                    "i": mp.i,
                    "j": mp.j,
                    "dist": mp.dist,
                    "ts_i": ts[mp.i] if mp.i < len(ts) else None,
                    "ts_j": ts[mp.j] if mp.j < len(ts) else None,
                }
                for mp in motifs
            ],
        }
        # Paths
        target_dir = Path(lake_root) / "gold" / "motif" / f"symbol={symbol}" / f"timeframe={timeframe}" / f"w={m}"
        out_path = target_dir / "cohorts.parquet"
        actual = write_records_parquet_or_jsonl([record], out_path)
        written.append(actual)
        # Content-addressed copy
        try:
            h = content_hash_file(actual)
            ca_root = str(Path(lake_root) / "gold" / "motif" / "_content")
            ext = Path(actual).suffix.lstrip(".") or "parquet"
            ca_target = ca_path(ca_root, h, leaf_name="cohorts", ext=ext)
            ensure_dir(ca_target)
            # copy
            import shutil

            shutil.copyfile(actual, ca_target)
        except Exception:
            pass
    return written


def _load_tiingo_eod_close_series(root: Path, symbol: str) -> Tuple[List[str], List[float]]:
    p = Path(root) / "eod" / f"{symbol}_1d.csv"
    rows = read_csv_records(p)
    ts: List[str] = []
    xs: List[float] = []
    for r in rows:
        ts.append(str(r.get("ts_utc")))
        try:
            xs.append(float(r.get("close")))
        except Exception:
            xs.append(float("nan"))
    return ts, xs


def mine_motif_pair_from_fixtures(
    *,
    lake_root: str,
    fixtures_root: Path,
    symbol_a: str,
    symbol_b: str,
    timeframe: str,
    windows: Iterable[int],
    detrend: str = "none",
    surrogates: int = 0,
    seed: int | None = None,
    maxlen: int | None = None,
    pair_null: str = "lag",
) -> List[str]:
    """Mine pair motifs from Tiingo EOD fixtures and write cohorts under gold/motif_pairs.

    Returns list of file paths written.
    """
    if timeframe != "1d":
        # Only EOD fixtures supported in this scaffold
        return []
    ts_a, xa = _load_tiingo_eod_close_series(fixtures_root, symbol_a)
    ts_b, xb = _load_tiingo_eod_close_series(fixtures_root, symbol_b)
    # Align by intersecting timestamps
    idx_a = {t: i for i, t in enumerate(ts_a)}
    idx_b = {t: i for i, t in enumerate(ts_b)}
    common = sorted(set(ts_a) & set(ts_b))
    if len(common) < 64:  # minimal length for motif windows
        return []
    # Cap length to keep naive O(n^2) profile tractable; configurable via arg or env
    cap = maxlen
    if cap is None:
        try:
            cap = int(os.environ.get("QEDGE_MOTIF_MAXLEN", "400"))
        except Exception:
            cap = 400
    if cap and len(common) > cap:
        common = common[-cap:]
    xa2 = [xa[idx_a[t]] for t in common]
    xb2 = [xb[idx_b[t]] for t in common]
    if detrend == "zscore":
        xa2 = _zscore_window(xa2)
        xb2 = _zscore_window(xb2)
    written: List[str] = []
    for m in windows:
        prof, nn = _matrix_profile_pair_naive(xa2, xb2, m)
        if not prof:
            continue
        motifs = _extract_motifs(prof, nn, m, max_pairs=3)
        d_obs = min(prof) if prof else float("inf")
        pval = _surrogate_pvalue_pair(xa2, xb2, m, observed=d_obs, surrogates=surrogates, seed=seed, mode=pair_null)
        record = {
            "symbol_a": symbol_a,
            "symbol_b": symbol_b,
            "timeframe": timeframe,
            "window": m,
            "n": len(common),
            "p_value": pval,
            "significant": bool(pval < 0.1),
            "motifs": [
                {
                    "i": mp.i,
                    "j": mp.j,
                    "dist": mp.dist,
                    "ts_i": common[mp.i] if mp.i < len(common) else None,
                    "ts_j": common[mp.j] if mp.j < len(common) else None,
                }
                for mp in motifs
            ],
        }
        target_dir = (
            Path(lake_root)
            / "gold"
            / "motif_pairs"
            / f"symbolA={symbol_a}"
            / f"symbolB={symbol_b}"
            / f"timeframe={timeframe}"
            / f"w={m}"
        )
        out_path = target_dir / "cohorts.parquet"
        actual = write_records_parquet_or_jsonl([record], out_path)
        written.append(actual)
        try:
            h = content_hash_file(actual)
            ca_root = str(Path(lake_root) / "gold" / "motif_pairs" / "_content")
            ext = Path(actual).suffix.lstrip(".") or "parquet"
            ca_target = ca_path(ca_root, h, leaf_name="cohorts", ext=ext)
            ensure_dir(ca_target)
            import shutil

            shutil.copyfile(actual, ca_target)
        except Exception:
            pass
    return written

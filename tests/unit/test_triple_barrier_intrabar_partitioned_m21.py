from __future__ import annotations

from pathlib import Path

from qedge.labeling.triple_barrier.core import compute_triple_barrier, label_from_lake_bronze_multi
from qedge.utils.io import write_records_parquet_or_jsonl


def test_intrabar_tie_policy_pt_vs_sl():
    # Craft tiny series where the next bar has both high above PT and low below SL
    prices = [100.0, 101.0, 100.5]
    highs = [100.0, 105.0, 100.6]
    lows = [100.0, 95.0, 100.4]
    ts = ["2020-01-01T00:00:00", "2020-01-01T00:01:00", "2020-01-01T00:02:00"]
    # With intrabar and tie_policy=pt, label at i=1 should be +1
    recs_pt = compute_triple_barrier(
        prices=prices,
        ts_utc=ts,
        vol_horizon=2,
        pt_mult=0.5,
        sl_mult=0.5,
        max_hold=2,
        highs=highs,
        lows=lows,
        use_intrabar=True,
        tie_policy="pt",
    )
    # Find record for ts_utc == ts[1]
    r1_pt = next((r for r in recs_pt if r.ts_utc == ts[1]), None)
    assert r1_pt is not None and r1_pt.label == 1 and r1_pt.outcome == "pt"

    recs_sl = compute_triple_barrier(
        prices=prices,
        ts_utc=ts,
        vol_horizon=2,
        pt_mult=0.5,
        sl_mult=0.5,
        max_hold=2,
        highs=highs,
        lows=lows,
        use_intrabar=True,
        tie_policy="sl",
    )
    r1_sl = next((r for r in recs_sl if r.ts_utc == ts[1]), None)
    assert r1_sl is not None and r1_sl.label == -1 and r1_sl.outcome == "sl"


def _mk_bronze_bars(root: Path, symbol: str, timeframe: str, dt: str, closes: list[float]):
    base = root / "bronze" / "market_bars" / f"symbol={symbol}" / f"timeframe={timeframe}" / f"dt={dt}"
    out = base / "part-0000.parquet"
    rows = []
    for i, c in enumerate(closes):
        rows.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "ts_utc": f"2020-01-01T00:{i:02d}:00",
            "close": float(c),
            "high": float(c) + 0.5,
            "low": float(c) - 0.5,
        })
    write_records_parquet_or_jsonl(rows, out)


def test_partitioned_output_and_path(tmp_path: Path):
    lake = tmp_path / "lake"
    _mk_bronze_bars(lake, "SPY", "1d", "2020-01-01", [100.0, 100.5, 100.2, 101.0])
    out = label_from_lake_bronze_multi(
        lake_root=lake,
        pairs=[("SPY", "1d")],
        vol_horizon=3,
        pt_mult=1.0,
        sl_mult=1.0,
        max_hold=2,
        use_intrabar=True,
        tie_policy="pt",
        vol_estimator="std",
        ewma_span=20,
        edge_id="e3",
        output_layout="partitioned",
    )
    # Expect out to be the labels directory and files under it
    assert out.endswith("/gold/e3/labels") or out.endswith("\\gold\\e3\\labels")
    p = Path(out)
    assert p.exists() and p.is_dir()
    files = list(p.rglob("part-0000.*"))
    assert files, "Expected partitioned label files"


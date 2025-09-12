from __future__ import annotations

from pathlib import Path

from qedge.labeling.triple_barrier.core import compute_triple_barrier, write_labels


def _prices_from_returns(p0: float, rets: list[float]) -> list[float]:
    px = [p0]
    for r in rets:
        px.append(px[-1] * (1.0 + r))
    return px


def test_triple_barrier_uptrend_hits_pt():
    # Returns with upward drift and some variance -> pt should be hit for some i
    rets = [0.005, 0.015, 0.010, 0.020, -0.005, 0.010, 0.005]
    prices = _prices_from_returns(100.0, rets)
    recs = compute_triple_barrier(
        prices=prices,
        vol_horizon=3,
        pt_mult=1.0,
        sl_mult=1.0,
        max_hold=3,
    )
    assert recs, "Expected some labeled records"
    assert any(r.outcome == "pt" and r.label == 1 for r in recs)


def test_triple_barrier_downtrend_hits_sl():
    rets = [-0.010, -0.020, 0.005, -0.015, -0.010, -0.005]
    prices = _prices_from_returns(100.0, rets)
    recs = compute_triple_barrier(
        prices=prices,
        vol_horizon=3,
        pt_mult=1.0,
        sl_mult=1.0,
        max_hold=3,
    )
    assert recs, "Expected some labeled records"
    assert any(r.outcome == "sl" and r.label == -1 for r in recs)


def test_triple_barrier_timeout_when_multipliers_large():
    # Small noise but large multipliers -> barrier widths bigger than short-horizon moves
    rets = [0.001, -0.0015, 0.0005, 0.0008, -0.0007, 0.0009, -0.0006, 0.0004]
    prices = _prices_from_returns(100.0, rets)
    recs = compute_triple_barrier(
        prices=prices,
        vol_horizon=3,
        pt_mult=5.0,
        sl_mult=5.0,
        max_hold=2,
    )
    assert recs, "Expected some labeled records"
    assert all(r.outcome == "timeout" and r.label == 0 for r in recs)


def test_write_labels_creates_gold_path(tmp_path: Path):
    # Create small set of records and write to data_lake-like root
    prices = _prices_from_returns(100.0, [0.01, -0.005, 0.006, -0.002, 0.004, 0.001])
    recs = compute_triple_barrier(
        prices=prices,
        vol_horizon=3,
        pt_mult=1.0,
        sl_mult=1.0,
        max_hold=3,
    )
    lake_root = tmp_path / "lake"
    out = write_labels(recs, lake_root=lake_root, edge_id="e1")
    assert out, "Expected a concrete file path"
    assert Path(out).exists(), f"Expected output file to exist: {out}"
    # Path should live under gold/e1 and be named labels.(parquet|jsonl)
    assert "/gold/e1/" in str(out)
    assert Path(out).name.startswith("labels.")


from __future__ import annotations

from pathlib import Path
from typer.testing import CliRunner

from qedge.cli.main import app
from qedge.labeling.discovery import discover_bronze_pairs
from qedge.utils.io import write_records_parquet_or_jsonl


runner = CliRunner()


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
        })
    write_records_parquet_or_jsonl(rows, out)


def test_discover_pairs(tmp_path: Path):
    lake = tmp_path / "lake"
    _mk_bronze_bars(lake, "SPY", "1d", "2020-01-01", [100.0, 101.0, 102.0])
    _mk_bronze_bars(lake, "QQQ", "1d", "2020-01-02", [200.0, 201.0, 199.0])
    pairs = discover_bronze_pairs(lake)
    assert ("SPY", "1d") in pairs and ("QQQ", "1d") in pairs
    pairs_spy = discover_bronze_pairs(lake, symbols=["SPY"]) 
    assert pairs_spy == [("SPY", "1d")]


def test_cli_label_from_lake_autodiscovery(tmp_path: Path, monkeypatch):
    # Create lake under repo default path so CLI sees it via config.paths.lake_root
    lake = Path("data_lake")
    # Ensure clean minimal area
    _mk_bronze_bars(lake, "SPY", "1d", "2020-01-01", [100.0, 100.5, 100.2, 101.0, 100.8])
    # Run CLI with from-lake and auto-discovery (no --symbol)
    result = runner.invoke(app, [
        "label", "triple-barrier",
        "--edge-id", "e2",
        "--from-lake",
        "--timeframes", "1d",
    ])
    assert result.exit_code == 0, result.stdout
    # Expect labels written and registry updated
    import glob
    out_glob = "data_lake/gold/e2/labels.*"
    outs = glob.glob(out_glob)
    assert outs, f"Expected labels written under {out_glob}"
    reg = Path("data_lake/registry/edges/e2.yaml")
    assert reg.exists(), "Expected registry edge YAML updated/created"


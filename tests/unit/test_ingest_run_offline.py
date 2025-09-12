from pathlib import Path
from types import SimpleNamespace
from typer import BadParameter
from qedge.cli.modules.data import ingest_run


def _write_tmp_config(tmp_path: Path) -> Path:
    cfg = tmp_path / "global.yaml"
    lake = tmp_path / "lake"
    lake.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        """
paths:
  lake_root: """.strip()
        + str(lake)
        + "\n",
        encoding="utf-8",
    )
    return cfg


def test_ingest_run_tiingo_offline(tmp_path: Path):
    cfg = _write_tmp_config(tmp_path)
    ctx = SimpleNamespace(obj={"config_data": {"paths": {"lake_root": str(tmp_path / "lake")}}})
    ingest_run(
        ctx,
        since="2025-01-02",
        provider="tiingo",
        symbols="SPY",
        universe=None,
        timeframe="1d",
        fixtures_dir=Path("tests/data/fixtures"),
    )
    # Expect partition for 2025-01-02 only
    part_dir = tmp_path / "lake" / "raw" / "provider=tiingo" / "asset_class=equity" / "symbol=SPY" / "timeframe=1d" / "date=2025-01-02"
    # .jsonl when pyarrow is absent in CI; tolerate either suffix
    candidates = [part_dir / "part-0000.jsonl", part_dir / "part-0000.parquet"]
    assert any(p.exists() for p in candidates)


def test_ingest_run_polygon_offline(tmp_path: Path):
    cfg = _write_tmp_config(tmp_path)
    ctx = SimpleNamespace(obj={"config_data": {"paths": {"lake_root": str(tmp_path / "lake")}}})
    ingest_run(
        ctx,
        since="2025-01-02",
        provider="polygon",
        symbols="SPY",
        universe=None,
        timeframe="1min",
        fixtures_dir=Path("tests/data/fixtures"),
    )
    # Manifest written under lake-root/registry/manifests
    man_dir = tmp_path / "lake" / "registry" / "manifests"
    assert man_dir.exists()
    assert any(str(p).endswith(".json") for p in man_dir.iterdir())

def test_ingest_run_validations(tmp_path: Path):
    cfg = _write_tmp_config(tmp_path)
    ctx = SimpleNamespace(obj={"config_data": {"paths": {"lake_root": str(tmp_path / "lake")}}})
    # Invalid provider
    try:
        ingest_run(
            ctx,
            since=None,
            provider="bad",
            symbols="SPY",
            universe=None,
            timeframe="1d",
            fixtures_dir=Path("tests/data/fixtures"),
        )
        assert False, "expected BadParameter"
    except BadParameter:
        pass
    # Tiingo wrong timeframe
    try:
        ingest_run(
            ctx,
            since=None,
            provider="tiingo",
            symbols="SPY",
            universe=None,
            timeframe="1min",
            fixtures_dir=Path("tests/data/fixtures"),
        )
        assert False, "expected BadParameter"
    except BadParameter:
        pass
    # Polygon wrong timeframe
    try:
        ingest_run(
            ctx,
            since=None,
            provider="polygon",
            symbols="SPY",
            universe=None,
            timeframe="1d",
            fixtures_dir=Path("tests/data/fixtures"),
        )
        assert False, "expected BadParameter"
    except BadParameter:
        pass
    # Successful polygon ingest to generate outputs
    ingest_run(
        ctx,
        since="2025-01-02",
        provider="polygon",
        symbols="SPY",
        universe=None,
        timeframe="1min",
        fixtures_dir=Path("tests/data/fixtures"),
    )
    # Expect partitions for 2025-01-02 and 2025-01-03
    base = tmp_path / "lake" / "raw" / "provider=polygon" / "asset_class=equity" / "symbol=SPY" / "timeframe=1min"
    d2 = base / "date=2025-01-02"
    d3 = base / "date=2025-01-03"
    c2 = [d2 / "part-0000.jsonl", d2 / "part-0000.parquet"]
    c3 = [d3 / "part-0000.jsonl", d3 / "part-0000.parquet"]
    assert any(p.exists() for p in c2)
    assert any(p.exists() for p in c3)

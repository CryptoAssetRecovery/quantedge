from pathlib import Path

import pytest

from qedge.catalog.registry import (
    list_contracts,
    get_contract,
    table_path,
    validate_partitions,
)


def test_get_known_contracts():
    # Ensure a few expected contracts are present
    ids = {c.table_id for c in list_contracts()}
    assert "bronze.market_bars" in ids
    assert "silver.features_market" in ids


def test_table_path_builds_partitioned_path(tmp_path: Path):
    # No FS I/O; just string building
    root = tmp_path.as_posix()
    p = table_path(
        lake_root=root,
        stage="bronze",
        name="market_bars",
        partitions={"symbol": "ES", "timeframe": "1h", "dt": "2025-09-07"},
    )
    assert p.endswith("/bronze/market_bars/symbol=ES/timeframe=1h/dt=2025-09-07")
    # Path is not created on disk
    assert not Path(p).exists()


def test_validate_partitions_missing_keys():
    c = get_contract("bronze", "market_bars")
    with pytest.raises(ValueError):
        validate_partitions(c, {"symbol": "ES"})


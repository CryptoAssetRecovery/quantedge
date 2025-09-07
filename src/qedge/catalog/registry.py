from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Dict, List, Optional


@dataclass(frozen=True)
class TableContract:
    stage: str           # bronze|silver|gold
    name: str            # table name (e.g., market_bars, macro_series)
    partitions: List[str]
    description: str

    @property
    def table_id(self) -> str:
        return f"{self.stage}.{self.name}"


# Minimal contracts (scaffold) aligned with plan.md §5
CONTRACTS: Dict[str, TableContract] = {
    # Bronze
    "bronze.market_bars": TableContract(
        stage="bronze",
        name="market_bars",
        partitions=["symbol", "timeframe", "dt"],
        description="OHLCV bars partitioned by symbol/timeframe/date",
    ),
    "bronze.macro_series": TableContract(
        stage="bronze",
        name="macro_series",
        partitions=["series_id", "vintage_date"],
        description="Macro series with vintages",
    ),
    # Silver
    "silver.features_market": TableContract(
        stage="silver",
        name="features_market",
        partitions=["symbol", "timeframe", "dt"],
        description="ASOF-joined market feature views",
    ),
}


def list_contracts() -> List[TableContract]:
    return list(CONTRACTS.values())


def get_contract(stage: str, name: str) -> TableContract:
    key = f"{stage}.{name}"
    if key not in CONTRACTS:
        raise KeyError(f"Unknown table contract: {key}")
    return CONTRACTS[key]


def validate_partitions(contract: TableContract, parts: Dict[str, str]) -> None:
    missing = [k for k in contract.partitions if k not in parts]
    if missing:
        raise ValueError(f"Missing partition keys: {', '.join(missing)} for {contract.table_id}")


def table_path(
    lake_root: str | PurePosixPath,
    stage: str,
    name: str,
    partitions: Optional[Dict[str, str]] = None,
) -> str:
    """Build a partitioned table path under the lake without any filesystem I/O.

    Pattern: <lake_root>/<stage>/<name>/<k>=<v>/... (no filename)
    """
    contract = get_contract(stage, name)
    p = PurePosixPath(str(lake_root)) / contract.stage / contract.name
    if partitions:
        validate_partitions(contract, partitions)
        for k in contract.partitions:
            v = partitions[k]
            p = p / f"{k}={v}"
    return str(p)


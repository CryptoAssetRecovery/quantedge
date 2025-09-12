from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple


def discover_bronze_pairs(
    lake_root: str | Path,
    *,
    symbols: Optional[Iterable[str]] = None,
    timeframes: Optional[Iterable[str]] = None,
) -> List[Tuple[str, str]]:
    """Discover available (symbol, timeframe) pairs under bronze market_bars.

    Scans: <lake_root>/bronze/market_bars/symbol=*/timeframe=*/dt=*/part-*
    Returns unique pairs with at least one part file present.
    Optional filters limit to specified symbols/timeframes.
    """
    root = Path(lake_root) / "bronze" / "market_bars"
    out: Set[Tuple[str, str]] = set()
    if not root.exists():
        return []
    sym_filter = set(s.strip() for s in (symbols or []) if s and s.strip()) or None
    tf_filter = set(t.strip() for t in (timeframes or []) if t and t.strip()) or None
    for sym_dir in sorted(root.glob("symbol=*")):
        sym = sym_dir.name.split("=", 1)[1]
        if sym_filter and sym not in sym_filter:
            continue
        for tf_dir in sorted(sym_dir.glob("timeframe=*")):
            tf = tf_dir.name.split("=", 1)[1]
            if tf_filter and tf not in tf_filter:
                continue
            # Require at least one part file in any dt partition
            has_data = False
            for dt_dir in tf_dir.glob("dt=*"):
                parts = list(dt_dir.glob("part-*"))
                if parts:
                    has_data = True
                    break
            if has_data:
                out.add((sym, tf))
    return sorted(out)


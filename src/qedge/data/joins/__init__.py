from __future__ import annotations

"""Join utilities for data alignment (ASOF policies).

This package currently provides a minimal, dependency-light backward ASOF join over
sorted records. It is intended for golden/synthetic datasets and unit tests until
we wire in Polars/DuckDB implementations.
"""

from .backward import (
    backward_asof_macro_to_market,
    et_to_utc,
    parse_release_time_et,
)

__all__ = [
    "backward_asof_macro_to_market",
    "et_to_utc",
    "parse_release_time_et",
]

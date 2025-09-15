from __future__ import annotations

"""Minimal DuckDB view definitions (SQL text generator).

This module emits SQL statements to define logical views over the lake
without performing any heavy I/O at generation time.
"""

from typing import List


def minimal_views_sql(lake_root: str = "data_lake") -> str:
    bronze = f"{lake_root}/bronze"
    silver = f"{lake_root}/silver"

    stmts: List[str] = []
    stmts.append("CREATE SCHEMA IF NOT EXISTS bronze;")
    stmts.append("CREATE SCHEMA IF NOT EXISTS silver;")

    # Market bars (bronze) logical union over partitions; limit 0 to keep view light for now
    stmts.append(
        (
            """
            -- NOTE: Apply after first files exist; read_parquet with empty globs may error.
            CREATE OR REPLACE VIEW bronze.market_bars AS
            SELECT * FROM read_parquet(
                '%s/market_bars/symbol=*/timeframe=*/dt=*/part-*.parquet'
            )
            WHERE 1=0;
            """
        ) % bronze
    )

    # Macro series (bronze)
    stmts.append(
        (
            """
            CREATE OR REPLACE VIEW bronze.macro_series AS
            SELECT * FROM read_parquet(
                '%s/macro_series/series_id=*/vintage_date=*/part-*.parquet'
            )
            WHERE 1=0;
            """
        ) % bronze
    )

    # Features (silver)
    stmts.append(
        (
            """
            CREATE OR REPLACE VIEW silver.features_market AS
            SELECT * FROM read_parquet(
                '%s/features_market/symbol=*/timeframe=*/dt=*/part-*.parquet'
            )
            WHERE 1=0;
            """
        ) % silver
    )

    return "\n".join(stmts) + "\n"

from __future__ import annotations

"""Execution table schemas (lightweight contracts).

These are minimal, declarative field name sets used by tests and writers
to keep consistency without introducing a schema library dependency here.
"""

ORDERS_FIELDS = (
    "ts_utc",
    "edge_id",
    "symbol",
    "side",
    "qty",
    "order_type",
    "limit_price",
    "router",
    "order_id",
    "status",
)

FILLS_FIELDS = (
    "ts_utc",
    "order_id",
    "symbol",
    "side",
    "qty",
    "fill_price",
    "fees_usd",
    "router",
    "venue",
    "liquidity_flag",
)

IS_SLIPPAGE_FIELDS = (
    "order_id",
    "decision_ts_utc",
    "decision_ref_px",
    "fill_px",
    "is_bps",
    "slippage_bps",
    "model",
    "cost_profile_id",
)

DAY_SUMMARY_FIELDS = (
    "date",
    "router",
    "edge_id",
    "symbol",
    "filled_qty",
    "fees_usd",
    "pnl_mark_usd",
    "pnl_net_usd",
    "n_fills",
    "avg_is_bps",
    "avg_slippage_bps",
)

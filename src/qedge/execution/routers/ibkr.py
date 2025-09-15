from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List


@dataclass
class Order:
    ts_utc: str
    edge_id: str
    symbol: str
    side: str  # BUY/SELL
    qty: float
    order_type: str  # MKT/LMT
    limit_price: float | None
    router: str = "ibkr"
    order_id: str = ""
    status: str = "new"


def route_market_orders(orders: List[Order]) -> List[Dict]:
    """Simulate immediate-or-cancel fills for market orders.

    Returns a list of fill dicts with stable fields expected by the CLI.
    """
    out: List[Dict] = []
    for o in orders:
        out.append(
            {
                "ts_utc": o.ts_utc,
                "order_id": o.order_id,
                "edge_id": o.edge_id,
                "symbol": o.symbol,
                "side": o.side,
                "qty": o.qty,
                # router-specific annotations
                "router": o.router,
                "venue": "SIM",
                "liquidity_flag": "T",  # taken by default
            }
        )
    return out

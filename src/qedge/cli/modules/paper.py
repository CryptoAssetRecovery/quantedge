from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


from pathlib import Path
from typing import List, Dict, Any

from qedge.execution.slippage.halfspread import halfspread_fill_price as _half_fill, is_and_slippage_bps as _is_half
from qedge.execution.slippage.impact import impact_fill_price as _impact_fill, is_and_slippage_bps as _is_imp
from qedge.execution.routers import ibkr as router_ibkr
from qedge.execution.routers import fcm as router_fcm
from qedge.utils.io import ensure_dir, write_records_parquet_or_jsonl, read_records_parquet_or_jsonl
from qedge.utils.hashing import content_hash_file, content_hash_json
from qedge.utils.paths import ca_path
from qedge.execution.reconcile import aggregate_day


app = typer.Typer(help="Paper execution and reconciliation")


@app.command("run")
def run(
    ctx: typer.Context,
    edges: str | None = typer.Option(None, "--edges"),
    book: str | None = typer.Option(None, "--book"),
    router: str = typer.Option("ibkr", "--router", help="ibkr|fcm"),
    cadence: str = typer.Option("eod", "--cadence", help="hourly|eod"),
    slippage_model: str = typer.Option("halfspread", "--slippage-model"),
):
    logger = logging.getLogger("qedge.paper")
    if router not in {"ibkr", "fcm"}:
        raise typer.BadParameter("--router must be ibkr|fcm")
    if cadence not in {"hourly", "eod"}:
        raise typer.BadParameter("--cadence must be hourly|eod")
    if slippage_model not in {"halfspread", "impact"}:
        raise typer.BadParameter("--slippage-model must be halfspread|impact")
    payload = {
        "action": "paper.run",
        "edges": edges,
        "book": book,
        "router": router,
        "cadence": cadence,
        "slippage_model": slippage_model,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan paper run", extra=payload)
    # resolve context
    ctx_obj = ctx.obj or {}
    dry_run = bool(ctx_obj.get("dry_run", False))
    config_data = ctx_obj.get("config_data") if isinstance(ctx_obj.get("config_data"), dict) else {}
    lake_root = (config_data.get("paths", {}) or {}).get("lake_root", "data_lake")
    # derive edges list
    edge_ids: List[str] = []
    if edges:
        edge_ids = [e.strip() for e in str(edges).split(",") if e.strip()]
    elif book and book == "all-live":
        # Try to discover live/canary edges from registry; fallback to demo
        try:
            import yaml  # type: ignore
            edges_dir = Path(lake_root) / "registry" / "edges"
            for p in sorted(edges_dir.glob("*.yaml")):
                try:
                    data = yaml.safe_load(p.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and str(data.get("status", "")).lower() in {"live", "canary"}:
                        eid = str(data.get("edge_id") or p.stem)
                        edge_ids.append(eid)
                except Exception:
                    continue
        except Exception:
            pass
        if not edge_ids:
            edge_ids = ["demo_live_edge"]
    else:
        edge_ids = []
    # Build orders
    now_iso = start.replace(microsecond=0).isoformat()
    orders: List[router_ibkr.Order] = []
    symbol_default = "MES"
    order_root = Path(lake_root) / "gold" / "execution" / f"day={start.date().isoformat()}" / f"router={router}"
    ensure_dir(order_root / "orders.parquet")
    # Choose router module
    router_mod = router_ibkr if router == "ibkr" else router_fcm
    # Build simple orders per edge
    for eid in edge_ids:
        side = "BUY" if int(content_hash_json({"e": eid})[:2], 16) % 2 == 1 else "SELL"
        orders.append(
            router_mod.Order(
                ts_utc=now_iso,
                edge_id=eid,
                symbol=symbol_default,
                side=side,
                qty=1.0,
                order_type="MKT",
                limit_price=None,
                router=router,
                order_id=f"ord-{content_hash_json({'e': eid, 'ts': now_iso})[:12]}",
                status="accepted",
            )
        )
    # Simulate fills
    fills_raw: List[Dict[str, Any]] = []
    orders_dicts: List[Dict[str, Any]] = []
    for o in orders:
        orders_dicts.append({
            "ts_utc": o.ts_utc,
            "edge_id": o.edge_id,
            "symbol": o.symbol,
            "side": o.side,
            "qty": o.qty,
            "order_type": o.order_type,
            "limit_price": o.limit_price,
            "router": o.router,
            "order_id": o.order_id,
            "status": o.status,
        })
    fills_stub = router_mod.route_market_orders(orders)
    # Apply slippage model + simple fees
    from qedge.execution.costs.profile import load_costs_profile
    costs = load_costs_profile(global_config=config_data or {})
    prof = costs.get("profile", {}) if isinstance(costs, dict) else {}
    fees_per_contract = float(((prof.get("ibkr", {}) or {}).get("futures_commission_per_contract", 0.85)) + ((prof.get("ibkr", {}) or {}).get("exchange_fees_per_contract", 1.25)))
    # Extract slippage params from costs profile if present
    halfspread_bps = 1.0
    impact_bps = 2.0
    try:
        sl = (prof.get("slippage") or {}) if isinstance(prof, dict) else {}
        if isinstance(sl, dict):
            halfspread_bps = float(sl.get("half_spread_bps", halfspread_bps))
            impact_bps = float(sl.get("impact_bps", impact_bps))
        # Backward-compatible names
        halfspread_bps = float(prof.get("halfspread_bps", halfspread_bps))
    except Exception:
        pass
    for rec in fills_stub:
        decision_ref_px = 100.0
        if slippage_model == "halfspread":
            fill_px = _half_fill(decision_ref_px, rec.get("side", "BUY"), halfspread_bps=halfspread_bps)
            is_s = _is_half(decision_ref_px, fill_px, rec.get("side", "BUY"))
            model_name = "halfspread"
        else:
            fill_px = _impact_fill(decision_ref_px, rec.get("side", "BUY"), rec.get("qty", 0.0), impact_bps=impact_bps)
            is_s = _is_imp(decision_ref_px, fill_px, rec.get("side", "BUY"))
            model_name = "impact"
        qty = float(rec.get("qty", 0.0))
        rec2 = {
            **rec,
            "fill_price": float(fill_px),
            "fees_usd": float(fees_per_contract * qty),
        }
        fills_raw.append(rec2)
    # Prepare IS/slippage records
    is_rows: List[Dict[str, Any]] = []
    for rec in fills_raw:
        decision_ref_px = 100.0
        side = rec.get("side", "BUY")
        metrics = _is_half(decision_ref_px, rec.get("fill_price", decision_ref_px), side) if slippage_model == "halfspread" else _is_imp(decision_ref_px, rec.get("fill_price", decision_ref_px), side)
        is_rows.append({
            "order_id": rec.get("order_id"),
            "decision_ts_utc": now_iso,
            "decision_ref_px": decision_ref_px,
            "fill_px": rec.get("fill_price"),
            "is_bps": metrics["is_bps"],
            "slippage_bps": metrics["slippage_bps"],
            "model": slippage_model,
            "cost_profile_id": str(costs.get("profile_name", "default")),
        })
    targets_preview: List[str] = []
    ca_written: List[str] = []
    try:
        if not dry_run:
            # Write orders/fills/is tables
            p_orders = write_records_parquet_or_jsonl(orders_dicts, order_root / "orders.parquet")
            p_fills = write_records_parquet_or_jsonl(fills_raw, order_root / "fills.parquet")
            p_is = write_records_parquet_or_jsonl(is_rows, order_root / "is_slippage.parquet")
            # Content-addressed copies
            for p in (p_orders, p_fills, p_is):
                try:
                    h = content_hash_file(p)
                    ca_root = Path(lake_root) / "gold" / "execution" / "_content"
                    ext = Path(p).suffix.lstrip(".") or "parquet"
                    name = "orders" if ("orders." in str(p)) else ("fills" if "fills." in str(p) else "is_slippage")
                    ca_tgt = ca_path(str(ca_root), h, leaf_name=name, ext=ext)
                    ensure_dir(ca_tgt)
                    import shutil

                    shutil.copyfile(p, ca_tgt)
                    ca_written.append(ca_tgt)
                except Exception:
                    continue
        else:
            # Target previews only (content-address path based on identity payload)
            ident = {
                "edges": edge_ids,
                "router": router,
                "cadence": cadence,
                "ts": now_iso,
            }
            h = content_hash_json(ident)
            for name in ("orders", "fills", "is_slippage"):
                targets_preview.append(ca_path(str(Path(lake_root) / "gold" / "execution" / "_content"), h, leaf_name=name, ext="parquet"))
    except Exception as e:
        logger.debug("paper_run_write_failed", extra={"error": str(e)})
    # Write manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(
            action="paper.run",
            inputs=payload,
            targets=targets_preview if dry_run else ca_written,
            ctx_obj=(ctx.obj or {}),
            start_ts=start.isoformat(),
            end_ts=end.isoformat(),
            duration_ms=dur_ms,
            source_uris=[],
            target_uris=targets_preview if dry_run else ca_written,
        )
    except Exception:
        logging.getLogger("qedge.paper").debug("manifest_write_failed", extra={"action": "paper.run"})
    # Optional: run reconciliation on EOD cadence
    try:
        if not dry_run and cadence == "eod":
            # Trigger end-of-day reconciliation to produce day_summary
            aggregate_day(lake_root, start.date().isoformat())
    except Exception:
        logger.debug("paper_run_reconcile_failed")
    typer.echo(payload)


@app.command("reconcile")
def reconcile(
    ctx: typer.Context,
    date: str | None = typer.Option(None, "--date", help="YYYY-MM-DD"),
):
    logger = logging.getLogger("qedge.paper")
    payload = {"action": "paper.reconcile", "date": date}
    logger.info("Plan paper reconcile", extra=payload)
    start = datetime.now(timezone.utc)
    ctx_obj = ctx.obj or {}
    dry_run = bool(ctx_obj.get("dry_run", False))
    config_data = ctx_obj.get("config_data") if isinstance(ctx_obj.get("config_data"), dict) else {}
    lake_root = (config_data.get("paths", {}) or {}).get("lake_root", "data_lake")
    day = date or start.date().isoformat()
    targets: List[str] = []
    written: List[str] = []
    try:
        if not dry_run:
            written = aggregate_day(lake_root, day)
        else:
            # Preview target
            h = content_hash_json({"date": day, "action": "reconcile"})
            targets.append(ca_path(str(Path(lake_root) / "gold" / "execution" / "_content"), h, leaf_name="day_summary", ext="parquet"))
    except Exception as e:
        logger.debug("paper_reconcile_failed", extra={"error": str(e)})
    # Manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="paper.reconcile", inputs=payload, targets=(targets if dry_run else written), ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=(targets if dry_run else written))
    except Exception:
        logging.getLogger("qedge.paper").debug("manifest_write_failed", extra={"action": "paper.reconcile"})
    typer.echo(payload)

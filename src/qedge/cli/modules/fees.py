from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
import typer


app = typer.Typer(help="Cost and fee table maintenance")


@app.command("refresh")
def refresh(
    ctx: typer.Context,
    source: str = typer.Option("ibkr", "--source", help="ibkr|finra|exchanges"),
):
    logger = logging.getLogger("qedge.fees")
    if source not in {"ibkr", "finra", "exchanges"}:
        raise typer.BadParameter("--source must be ibkr|finra|exchanges")
    payload = {"action": "fees.refresh", "source": source}
    start = datetime.now(timezone.utc)
    logger.info("Plan fees refresh", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="fees.refresh", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.fees").debug("manifest_write_failed", extra={"action": "fees.refresh"})
    typer.echo(payload)


@app.command("show")
def show(
    ctx: typer.Context,
    as_of: str | None = typer.Option(None, "--as-of"),
    instrument: str | None = typer.Option(None, "--instrument", help="futures|equity|etf"),
):
    logger = logging.getLogger("qedge.fees")
    if instrument and instrument not in {"futures", "equity", "etf"}:
        raise typer.BadParameter("--instrument must be futures|equity|etf")
    payload = {"action": "fees.show", "as_of": as_of, "instrument": instrument}

    # Load costs profile from configs/validation/costs.yaml (scaffold-only)
    try:
        from qedge.execution.costs.profile import load_costs_profile

        cfg_path = ctx.obj.get("config") if isinstance(ctx.obj, dict) else "configs/global.yaml"
        cfg_dir = Path(cfg_path).parent if cfg_path else Path("configs")
        global_cfg = (ctx.obj or {}).get("config_data") if isinstance(ctx.obj, dict) else None
        loaded = load_costs_profile(configs_dir=cfg_dir, global_config=global_cfg)
        # Narrow to instrument-specific subset if requested
        prof_map = loaded.get("profile") or {}
        inst_map = prof_map.get(instrument) if instrument and isinstance(prof_map, dict) else None
        payload["costs"] = {
            "profile_name": loaded.get("profile_name"),
            "has_profile": bool(prof_map),
            **({"instrument_profile": inst_map} if isinstance(inst_map, dict) else {}),
        }
    except Exception:
        # Optional best-effort; keep stub behavior if anything goes wrong
        payload["costs"] = {"profile_name": None, "has_profile": False}
    logger.info("Plan fees show", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        start = datetime.now(timezone.utc)
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="fees.show", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logging.getLogger("qedge.fees").debug("manifest_write_failed", extra={"action": "fees.show"})
    typer.echo(payload)

from __future__ import annotations

import logging
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Miners: motifs, spreads, nonlinear, diagnostics")


@app.command("motif")
def motif(
    ctx: typer.Context,
    windows: str = typer.Option("20,60,120", "--windows"),
    symbols: str | None = typer.Option(None, "--symbols", help="symA:symB,..."),
    detrend: str = typer.Option("none", "--detrend", help="none|zscore|hp"),
    surrogates: int = typer.Option(0, "--surrogates", help="N synthetic tests"),
):
    logger = logging.getLogger("qedge.mine")
    allowed = {"none", "zscore", "hp"}
    if detrend not in allowed:
        raise typer.BadParameter("--detrend must be one of none|zscore|hp")
    if surrogates < 0:
        raise typer.BadParameter("--surrogates must be >= 0")
    # Validate windows as comma-separated positive ints
    try:
        ws = [int(x) for x in (w.strip() for w in windows.split(",")) if x]
    except ValueError as e:
        raise typer.BadParameter("--windows must be comma-separated integers") from e
    if not ws or any(w <= 0 for w in ws):
        raise typer.BadParameter("--windows must contain positive integers")
    start = datetime.now(timezone.utc)
    payload = {
        "action": "mine.motif",
        "windows": ws,
        "symbols": symbols,
        "detrend": detrend,
        "surrogates": surrogates,
    }
    logger.info("Plan mine motif", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="mine.motif", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "mine.motif"})
    typer.echo(payload)


@app.command("spreads")
def spreads(
    ctx: typer.Context,
    pairs_file: str | None = typer.Option(None, "--pairs-file"),
    pairs: str | None = typer.Option(None, "--pairs"),
    lookback: int = typer.Option(504, "--lookback"),
    break_test: str = typer.Option("gregory-hansen", "--break-test"),
):
    logger = logging.getLogger("qedge.mine")
    if bool(pairs_file) == bool(pairs):
        raise typer.BadParameter("Specify exactly one of --pairs-file or --pairs")
    if lookback <= 0:
        raise typer.BadParameter("--lookback must be > 0")
    start = datetime.now(timezone.utc)
    payload = {
        "action": "mine.spreads",
        "pairs_file": pairs_file,
        "pairs": pairs,
        "lookback": lookback,
        "break_test": break_test,
    }
    logger.info("Plan mine spreads", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="mine.spreads", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "mine.spreads"})
    typer.echo(payload)


@app.command("nonlinear")
def nonlinear(
    ctx: typer.Context,
    pairs_file: str | None = typer.Option(None, "--pairs-file"),
    windows: str = typer.Option("60,120", "--windows"),
    bootstrap: str = typer.Option("block", "--bootstrap", help="block|wild"),
):
    logger = logging.getLogger("qedge.mine")
    if not pairs_file:
        raise typer.BadParameter("--pairs-file is required for nonlinear")
    if bootstrap not in {"block", "wild"}:
        raise typer.BadParameter("--bootstrap must be block|wild")
    # validate windows list
    try:
        ws = [int(x) for x in (w.strip() for w in windows.split(",")) if x]
    except ValueError as e:
        raise typer.BadParameter("--windows must be comma-separated integers") from e
    if not ws or any(w <= 0 for w in ws):
        raise typer.BadParameter("--windows must contain positive integers")
    start = datetime.now(timezone.utc)
    payload = {
        "action": "mine.nonlinear",
        "pairs_file": pairs_file,
        "windows": ws,
        "bootstrap": bootstrap,
    }
    logger.info("Plan mine nonlinear", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="mine.nonlinear", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "mine.nonlinear"})
    typer.echo(payload)


@app.command("diagnostics")
def diagnostics(
    ctx: typer.Context,
    pairs_file: str | None = typer.Option(None, "--pairs-file"),
    scales: str = typer.Option("2-8w,3-12m", "--scales"),
):
    logger = logging.getLogger("qedge.mine")
    start = datetime.now(timezone.utc)
    payload = {"action": "mine.diagnostics", "pairs_file": pairs_file, "scales": scales}
    logger.info("Plan mine diagnostics", extra=payload)
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="mine.diagnostics", inputs=payload, targets=[], ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[], target_uris=[])
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "mine.diagnostics"})
    typer.echo(payload)

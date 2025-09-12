from __future__ import annotations

import logging
from pathlib import Path
from datetime import datetime, timezone
import typer


app = typer.Typer(help="Miners: motifs, spreads, nonlinear, diagnostics")


@app.command("motif")
def motif(
    ctx: typer.Context,
    windows: str = typer.Option("20,60,120", "--windows"),
    symbols: str | None = typer.Option(None, "--symbols", help="symA or symA:symB,..."),
    detrend: str = typer.Option("none", "--detrend", help="none|zscore|hp"),
    surrogates: int = typer.Option(0, "--surrogates", help="N synthetic tests"),
    timeframe: str = typer.Option("1min", "--timeframe", help="1min|1h|1d (M20 uses 1min for golden)"),
    golden_root: Path = typer.Option(Path("tests/data/golden/bronze"), "--golden-root", help="Path to tiny golden bronze dataset for M20"),
    fixtures_root: Path | None = typer.Option(None, "--fixtures-root", help="Path to fixtures root (e.g., tests/data/fixtures/tiingo) for pair mining"),
    maxlen: int | None = typer.Option(None, "--maxlen", help="Max aligned points (pair mining). Defaults to env QEDGE_MOTIF_MAXLEN or 400"),
    pair_null: str = typer.Option("lag", "--pair-null", help="Pair null: lag|shuffle|block"),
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
        "timeframe": timeframe,
        "golden_root": str(golden_root),
        "pair_null": pair_null,
    }
    logger.info("Plan mine motif", extra=payload)
    # If not dry-run, perform minimal mining on golden/fixtures data
    targets_written: list[str] = []
    if not (ctx.obj or {}).get("dry_run", False):
        try:
            lake_root = (ctx.obj or {}).get("paths", {}).get("lake_root", "data_lake")
            if symbols and ":" in symbols:
                # Pair mining from fixtures
                fr = fixtures_root or Path("tests/data/fixtures/tiingo")
                pairs = [p.strip() for p in symbols.split(",") if ":" in p]
                from qedge.miners.motif.cpu import mine_motif_pair_from_fixtures

                for pair in pairs:
                    a, b = pair.split(":", 1)
                    outs = mine_motif_pair_from_fixtures(
                        lake_root=lake_root,
                        fixtures_root=fr,
                        symbol_a=a,
                        symbol_b=b,
                        timeframe=timeframe,
                        windows=ws,
                        detrend=detrend,
                        surrogates=surrogates,
                        seed=(ctx.obj or {}).get("seed"),
                        maxlen=maxlen,
                        pair_null=pair_null,
                    )
                    targets_written.extend(outs)
            else:
                sym = None
                if symbols:
                    parts = [p.strip() for p in symbols.split(",") if p.strip()]
                    # take first token and first side of pair if given
                    if parts:
                        first = parts[0]
                        sym = first.split(":")[0]
                if not sym:
                    sym = "SPY"
                from qedge.miners.motif.cpu import mine_motif_from_golden

                targets_written = mine_motif_from_golden(
                    lake_root=lake_root,
                    input_root=golden_root,
                    symbol=sym,
                    timeframe=timeframe,
                    windows=ws,
                    detrend=detrend,
                    surrogates=surrogates,
                    seed=(ctx.obj or {}).get("seed"),
                )
        except Exception as e:
            logger.error("motif_mine_failed", extra={"error": str(e)})
    # Manifest
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="mine.motif", inputs=payload, targets=targets_written, ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[str(golden_root)], target_uris=targets_written)
    except Exception:
        logger.debug("manifest_write_failed", extra={"action": "mine.motif"})
    out = dict(payload)
    if targets_written:
        out["targets_written"] = targets_written
    typer.echo(out)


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

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
import typer


app = typer.Typer(help="Labeling: triple-barrier and meta-label scaffolding")


@app.command("triple-barrier")
def triple_barrier(
    ctx: typer.Context,
    edge_id: str = typer.Option(..., "--edge-id"),
    vol_horizon: int = typer.Option(20, "--vol-horizon"),
    pt_mult: float = typer.Option(1.5, "--pt-mult"),
    sl_mult: float = typer.Option(1.0, "--sl-mult"),
    max_hold: int = typer.Option(40, "--max-hold"),
    # Dev scaffolding flags (mirroring M20 pattern) to operate on tiny golden data
    symbol: str | None = typer.Option(None, "--symbol", help="Symbol for single-run (golden/from-lake)"),
    timeframe: str = typer.Option("1d", "--timeframe", help="1min|1h|1d (dev)"),
    golden_root: Path = typer.Option(
        Path("tests/data/golden/bronze"),
        "--golden-root",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
        help="Path to tiny golden bronze dataset (dev)",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan only, do not write outputs"),
    from_lake: bool = typer.Option(False, "--from-lake", help="Read bars from data_lake bronze instead of golden fixtures"),
    validate: bool = typer.Option(True, "--validate", help="Validate labels schema after write (lightweight)"),
    strict_schema: bool = typer.Option(False, "--strict-schema/--no-strict-schema", help="Use Pandera strict schema validation when available"),
    symbols: str | None = typer.Option(None, "--symbols", help="Comma list of symbols to include (from-lake only)"),
    timeframes: str | None = typer.Option(None, "--timeframes", help="Comma list of timeframes to include (from-lake only)"),
    write_registry: bool = typer.Option(True, "--write-registry/--no-write-registry", help="Write gold_table_uri to registry on success"),
    use_intrabar: bool = typer.Option(False, "--use-intrabar/--no-use-intrabar", help="Use intrabar (high/low) for barrier touches when available"),
    tie_policy: str = typer.Option("pt", "--tie-policy", help="When both PT and SL cross intrabar: pt|sl|neutral"),
    vol_estimator: str = typer.Option("std", "--vol-estimator", help="Vol estimator: std|ewma"),
    ewma_span: int = typer.Option(20, "--ewma-span", help="EWMA span if vol-estimator=ewma"),
    output_layout: str = typer.Option("single", "--output-layout", help="single|partitioned|both"),
    calibrate: bool = typer.Option(False, "--calibrate", help="Suggest pt/sl multipliers (no write; overrides write)"),
    apply_calibration: bool = typer.Option(False, "--apply-calibration", help="Apply suggested pt/sl for this run"),
):
    logger = logging.getLogger("qedge.label")
    if vol_horizon <= 0:
        raise typer.BadParameter("--vol-horizon must be > 0")
    if pt_mult <= 0 or sl_mult <= 0:
        raise typer.BadParameter("--pt-mult and --sl-mult must be > 0")
    if max_hold <= 0:
        raise typer.BadParameter("--max-hold must be > 0")
    if tie_policy not in {"pt", "sl", "neutral"}:
        raise typer.BadParameter("--tie-policy must be one of pt|sl|neutral")
    if vol_estimator not in {"std", "ewma"}:
        raise typer.BadParameter("--vol-estimator must be std|ewma")
    if output_layout not in {"single", "partitioned", "both"}:
        raise typer.BadParameter("--output-layout must be single|partitioned|both")
    payload = {
        "action": "label.triple-barrier",
        "edge_id": edge_id,
        "vol_horizon": vol_horizon,
        "pt_mult": pt_mult,
        "sl_mult": sl_mult,
        "max_hold": max_hold,
        "symbol": symbol,
        "timeframe": timeframe,
        "golden_root": str(golden_root),
        "from_lake": from_lake,
        "use_intrabar": use_intrabar,
        "tie_policy": tie_policy,
        "vol_estimator": vol_estimator,
        "ewma_span": ewma_span,
        "output_layout": output_layout,
    }
    start = datetime.now(timezone.utc)
    logger.info("Plan triple-barrier", extra=payload)
    targets_written: list[str] = []
    is_dry = bool(dry_run or (ctx.obj or {}).get("dry_run", False))
    if not is_dry:
        try:
            lake_root = (ctx.obj or {}).get("paths", {}).get("lake_root", "data_lake")
            # Optional calibration step (inspect-only or apply)
            if calibrate or apply_calibration:
                try:
                    from qedge.labeling.triple_barrier.calibrate import suggest_barriers
                    # Derive a price series for calibration: prefer lake (first pair) if from_lake, else golden
                    prices: list[float] = []
                    ts_list: list[str] = []
                    if from_lake:
                        # choose first discovered or provided pair
                        from qedge.labeling.discovery import discover_bronze_pairs
                        from qedge.labeling.triple_barrier.core import _load_lake_bars  # type: ignore
                        sym_list = [s.strip() for s in (symbols or "").split(",") if s.strip()] or None
                        tf_list = [t.strip() for t in (timeframes or "").split(",") if t.strip()] or None
                        pairs = [(symbol, timeframe)] if symbol else discover_bronze_pairs(lake_root, symbols=sym_list, timeframes=tf_list)
                        if pairs:
                            a_sym, a_tf = pairs[0]
                            rows = _load_lake_bars(Path(lake_root), a_sym, a_tf)
                            for r in rows:
                                ts_list.append(str(r.get("ts_utc")))
                                try:
                                    prices.append(float(r.get("close")))
                                except Exception:
                                    prices.append(float("nan"))
                    else:
                        from qedge.miners.motif.cpu import _load_bars_from_golden  # type: ignore
                        rows = _load_bars_from_golden(golden_root, symbol or "SPY", timeframe)
                        for r in rows:
                            ts_list.append(str(r.get("ts_utc")))
                            try:
                                prices.append(float(r.get("close")))
                            except Exception:
                                prices.append(float("nan"))
                    if prices:
                        rec = suggest_barriers(prices, ts_utc=ts_list, vol_horizon=vol_horizon, max_hold=max_hold, vol_estimator=vol_estimator, ewma_span=ewma_span)
                        payload["suggested_pt_mult"] = rec.get("pt_mult")
                        payload["suggested_sl_mult"] = rec.get("sl_mult")
                        if apply_calibration:
                            pt_mult = float(rec.get("pt_mult", pt_mult))
                            sl_mult = float(rec.get("sl_mult", sl_mult))
                    if calibrate and not apply_calibration:
                        # Skip writing; only report suggestions
                        targets_written = []
                        raise typer.Exit()
                except Exception as e:
                    logger.debug("calibration_failed", extra={"error": str(e)})
            if from_lake:
                from qedge.labeling.discovery import discover_bronze_pairs
                from qedge.labeling.triple_barrier.core import label_from_lake_bronze, label_from_lake_bronze_multi

                # Determine pairs: single vs discovery
                pairs: list[tuple[str, str]]
                if symbol:
                    pairs = [(symbol, timeframe)]
                else:
                    sym_list = [s.strip() for s in (symbols or "").split(",") if s.strip()] or None
                    tf_list = [t.strip() for t in (timeframes or "").split(",") if t.strip()] or None
                    pairs = discover_bronze_pairs(lake_root, symbols=sym_list, timeframes=tf_list)
                if not pairs:
                    raise RuntimeError("No (symbol,timeframe) pairs discovered under bronze")
                # If multiple, aggregate to one labels file; if single, reuse single helper
                if len(pairs) == 1:
                    sym, tf = pairs[0]
                    out = label_from_lake_bronze(
                        lake_root=lake_root,
                        symbol=sym,
                        timeframe=tf,
                        vol_horizon=vol_horizon,
                        pt_mult=pt_mult,
                        sl_mult=sl_mult,
                        max_hold=max_hold,
                        edge_id=edge_id,
                        use_intrabar=use_intrabar,
                        tie_policy=tie_policy,
                        vol_estimator=vol_estimator,
                        ewma_span=ewma_span,
                        output_layout=output_layout,
                    )
                else:
                    out = label_from_lake_bronze_multi(
                        lake_root=lake_root,
                        pairs=pairs,
                        vol_horizon=vol_horizon,
                        pt_mult=pt_mult,
                        sl_mult=sl_mult,
                        max_hold=max_hold,
                        use_intrabar=use_intrabar,
                        tie_policy=tie_policy,
                        vol_estimator=vol_estimator,
                        ewma_span=ewma_span,
                        edge_id=edge_id,
                        output_layout=output_layout,
                    )
            else:
                from qedge.labeling.triple_barrier.core import label_from_golden

                out = label_from_golden(
                    lake_root=lake_root,
                    input_root=golden_root,
                    symbol=(symbol or "SPY"),
                    timeframe=timeframe,
                    vol_horizon=vol_horizon,
                    pt_mult=pt_mult,
                    sl_mult=sl_mult,
                    max_hold=max_hold,
                    edge_id=edge_id,
                    use_intrabar=use_intrabar,
                    tie_policy=tie_policy,
                    vol_estimator=vol_estimator,
                    ewma_span=ewma_span,
                    output_layout=output_layout,
                )
            if out:
                targets_written.append(out)
                if validate:
                    try:
                        from qedge.labeling.triple_barrier.core import validate_labels_schema

                        ok, summary = validate_labels_schema(out)
                        if not ok:
                            logger.warning("labels_schema_invalid", extra=summary)
                        else:
                            logger.info("labels_schema_ok", extra=summary)
                        if strict_schema and ok:
                            try:
                                from qedge.labeling.triple_barrier.schema import validate_labels_schema_pandera

                                ok2, summary2 = validate_labels_schema_pandera(out)
                                if not ok2:
                                    logger.warning("labels_schema_strict_invalid", extra=summary2)
                                    ok = False
                                else:
                                    logger.info("labels_schema_strict_ok", extra=summary2)
                            except Exception as e2:
                                logger.debug("strict_validation_failed", extra={"error": str(e2)})
                        # Write gold_table_uri into registry if requested and validation passed
                        if write_registry and ok:
                            try:
                                from qedge.registry.storage.writeback import update_gold_table_uri

                                res = update_gold_table_uri(lake_root, edge_id=edge_id, uri=out)
                                logger.info("registry_writeback", extra=res)
                            except Exception as e2:
                                logger.warning("registry_writeback_failed", extra={"error": str(e2)})
                    except Exception as e:
                        logger.debug("labels_validation_failed", extra={"error": str(e)})
        except Exception as e:
            logger.error("label_triple_barrier_failed", extra={"error": str(e)})
    try:
        from qedge.utils.manifest import write_manifest
        end = datetime.now(timezone.utc)
        dur_ms = int((end - start).total_seconds() * 1000)
        write_manifest(action="label.triple-barrier", inputs=payload, targets=targets_written, ctx_obj=(ctx.obj or {}),
                       start_ts=start.isoformat(), end_ts=end.isoformat(), duration_ms=dur_ms,
                       source_uris=[str(golden_root)], target_uris=targets_written)
    except Exception:
        logging.getLogger("qedge.label").debug("manifest_write_failed", extra={"action": "label.triple-barrier"})
    out = dict(payload)
    if targets_written:
        out["targets_written"] = targets_written
    typer.echo(out)

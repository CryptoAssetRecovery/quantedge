from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

import typer
from qedge.logging import init_logging
from qedge.catalog import catalog_summary


app = typer.Typer(help="QuantEdge CLI — data, features, mining, validation, and ops")


# Global options (apply via callback)
def _version_callback(value: bool):
    from qedge import __version__

    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    config: Path = typer.Option(
        Path("configs/global.yaml"),
        "-c",
        "--config",
        help="Path to global config YAML",
        exists=False,
        readable=True,
    ),
    catalog: Path = typer.Option(
        Path("data_lake/catalogs/quantedge.duckdb"),
        "--catalog",
        help="DuckDB catalog path",
        exists=False,
        dir_okay=True,
        writable=False,
    ),
    env_file: Optional[Path] = typer.Option(
        Path(".env"),
        "--env-file",
        help="Environment file to load (KEY=VAL)",
        dir_okay=False,
        exists=False,
        readable=True,
    ),
    log_level: str = typer.Option(
        "INFO",
        "--log-level",
        help="Logging level",
        case_sensitive=False,
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Plan only, do not write outputs"
    ),
    seed: Optional[int] = typer.Option(None, "--seed", help="RNG seed"),
    run_id: Optional[str] = typer.Option(
        None, "--run-id", help="Override auto run id"
    ),
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit",
    ),
):
    """Establish global context and environment for subcommands."""
    ctx_warnings: list[str] = []
    # Lightweight env file loader (no dependency)
    if env_file and env_file.exists():
        for line in env_file.read_text().splitlines():
            if not line.strip() or line.strip().startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    # Configure logging via adapter (scaffold; stdlib fallback)
    init_logging(level=log_level)
    logger = logging.getLogger("qedge")
    logger.debug("Logging configured", extra={"level": (log_level or 'INFO').upper()})

    # Minimal config/catalog checks (no YAML parsing, no IO beyond existence)
    config_exists = Path(config).exists()
    catalog_path = Path(catalog)
    catalog_parent_exists = catalog_path.parent.exists()
    catalog_exists = catalog_path.exists()
    if config_exists:
        logger.info("Config file detected", extra={"config": str(config)})
        # Minimal, non-fatal YAML load into context (no side effects)
        config_data: dict | None = None
        try:
            # Optional dependency: PyYAML. If unavailable, skip parse gracefully.
            import yaml  # type: ignore

            text = Path(config).read_text(encoding="utf-8")
            loaded = yaml.safe_load(text)
            if isinstance(loaded, dict):
                config_data = loaded
                logger.debug(
                    "Parsed YAML config",
                    extra={"config_keys": sorted(list(config_data.keys()))},
                )
                # Lightweight validation of expected top-level keys
                expected_top = {"project", "paths", "mlflow", "runtime", "logging"}
                missing = sorted(list(expected_top - set(config_data.keys())))
                if missing:
                    msg = f"Config missing top-level keys: {', '.join(missing)}"
                    logger.warning(msg)
                    ctx_warnings.append(msg)
            else:
                # Keep structure simple; only dicts are injected into ctx
                logger.debug(
                    "Config parsed but not a mapping; ignoring",
                    extra={"type": type(loaded).__name__},
                )
        except ImportError:
            logger.debug("PyYAML not installed; skipping config parse")
        except Exception as e:
            logger.warning("Config parse failed", extra={"error": str(e)})
            ctx_warnings.append(f"Config parse failed: {e}")
    else:
        logger.warning("Config file not found", extra={"config": str(config)})
        ctx_warnings.append(f"Config not found: {config}")
    if catalog_parent_exists:
        logger.info(
            "Catalog parent present",
            extra={"catalog": str(catalog_path), "exists": catalog_exists},
        )
    else:
        logger.warning(
            "Catalog parent missing",
            extra={"catalog_parent": str(catalog_path.parent)},
        )
        ctx_warnings.append(f"Catalog parent missing: {catalog_path.parent}")

    ctx.obj = {
        "config": str(config),
        "catalog": str(catalog),
        "env_file": str(env_file) if env_file else None,
        "log_level": log_level.upper(),
        "dry_run": dry_run,
        "seed": seed,
        "run_id": run_id,
        "config_exists": config_exists,
        "catalog_exists": catalog_exists,
        # Only present if YAML was parsed into a mapping
        **({"config_data": config_data} if config_exists and 'config_data' in locals() and isinstance(locals().get('config_data'), dict) else {}),
        # Non-fatal validation notes
        "warnings": ctx_warnings,
        # Catalog summary (no I/O beyond metadata)
        "catalog_info": catalog_summary(catalog_path),
    }


# Subcommands are registered from local modules
from .modules import data, features, mine, label, validate, registry, paper, fees, monitor  # noqa: E402

app.add_typer(data.app, name="data")
app.add_typer(features.app, name="features")
app.add_typer(mine.app, name="mine")
app.add_typer(label.app, name="label")
app.add_typer(validate.app, name="validate")
app.add_typer(registry.app, name="registry")
app.add_typer(paper.app, name="paper")
app.add_typer(fees.app, name="fees")
app.add_typer(monitor.app, name="monitor")

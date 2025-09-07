from __future__ import annotations

import logging
import os
from typing import Optional


def _level_from_str(level: str) -> int:
    lvl = (level or "INFO").upper()
    return {
        "CRITICAL": logging.CRITICAL,
        "ERROR": logging.ERROR,
        "WARN": logging.WARN,
        "WARNING": logging.WARN,
        "INFO": logging.INFO,
        "DEBUG": logging.DEBUG,
        "NOTSET": logging.NOTSET,
    }.get(lvl, logging.INFO)


def init_logging(level: str = "INFO", json_env_var: str = "QEDGE_LOG_FORMAT", run_id: Optional[str] = None) -> None:
    """Initialize logging for CLI/services.

    - Honors env var `QEDGE_LOG_FORMAT` when set to `json` to attempt JSON logging.
    - Falls back to stdlib basicConfig if `structlog` is not available or format is not `json`.
    - Keeps configuration minimal at this stage (scaffold only).
    """
    fmt_pref = (os.getenv(json_env_var, "plain") or "plain").lower()
    lvl = _level_from_str(level)

    if fmt_pref == "json":
        try:
            import structlog  # type: ignore

            processors = [
                structlog.processors.TimeStamper(fmt="iso", key="ts"),
                structlog.processors.add_log_level,
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.JSONRenderer(),
            ]
            structlog.configure(processors=processors)
            logging.basicConfig(level=lvl)
            logger = structlog.get_logger("qedge")
            logger.debug("json_logging_enabled", run_id=run_id)
            return
        except Exception:
            # Fallback to stdlib if structlog is not present or misconfigured
            pass

    logging.basicConfig(
        level=lvl,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        force=True,
    )
    logging.getLogger("qedge").debug("plain_logging_enabled", extra={"run_id": run_id})


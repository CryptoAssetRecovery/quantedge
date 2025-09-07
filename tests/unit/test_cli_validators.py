import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_config_missing_keys_warns(tmp_path: Path):
    # Ensure PyYAML is available or skip
    pytest.importorskip("yaml")

    cfg = tmp_path / "cfg.yaml"
    # Intentionally only one of the expected top-level keys
    cfg.write_text("project: {name: quantedge}\n", encoding="utf-8")

    # Use a catalog path with an existing parent to isolate the config warning
    cat = tmp_path / "quantedge.duckdb"

    result = runner.invoke(app, ["-c", str(cfg), "--catalog", str(cat), "data", "ingest"])
    assert result.exit_code == 0
    stderr = (result.stderr or "")
    assert "Config missing top-level keys" in stderr


def test_catalog_parent_missing_warns(tmp_path: Path):
    # Catalog parent that doesn't exist
    cat = tmp_path / "no_parent" / "quantedge.duckdb"

    result = runner.invoke(app, ["--catalog", str(cat), "data", "ingest"])
    assert result.exit_code == 0
    stderr = (result.stderr or "")
    assert "Catalog parent missing" in stderr


def test_logging_adapter_plain_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Force plain logging via env var
    monkeypatch.setenv("QEDGE_LOG_FORMAT", "plain")
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text("project: {}\n", encoding="utf-8")
    result = runner.invoke(app, ["-c", str(cfg), "data", "validate"])
    assert result.exit_code == 0


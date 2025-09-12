import os
from glob import glob
from pathlib import Path

from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_features_materialize_includes_fsid_and_ca_outputs(tmp_path: Path):
    # Prefer JSONL writes to avoid pyarrow dependency in CI
    os.environ["QEDGE_IO_PREFER_JSONL"] = "1"

    # Run CLI to materialize minimal features from golden data
    result = runner.invoke(
        app,
        [
            "features",
            "build",
            "--set",
            "market",
            "--universe",
            "etf_core",
            "--timeframes",
            "1d",
            "--materialize",
            "--golden-root",
            "tests/data/golden/bronze",
        ],
    )
    assert result.exit_code == 0, result.output

    # Expect canonical outputs under silver/features_market for SPY
    canon_glob = "data_lake/silver/features_market/symbol=SPY/timeframe=1d/dt=*/part-0000.*"
    canon = sorted(glob(canon_glob))
    assert canon, f"Expected at least one canonical output: {canon_glob}"

    # Inspect one canonical file to ensure feature_set_id exists
    sample = canon[0]
    # JSONL expected due to env var; read a few lines
    assert sample.endswith(".jsonl")
    with open(sample, "r", encoding="utf-8") as f:
        line = f.readline().strip()
    assert line, "Expected at least one record in features output"
    assert "feature_set_id" in line, f"feature_set_id missing in output line: {line}"

    # Expect at least one content-addressed copy under _content
    ca_glob = "data_lake/silver/features_market/_content/*/*/features.*"
    ca = sorted(glob(ca_glob))
    assert ca, f"Expected content-addressed copies: {ca_glob}"


import os
from glob import glob
from pathlib import Path

from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_motif_miner_cpu_on_golden_minute(tmp_path: Path):
    # Prefer JSONL writes to avoid pyarrow dependency
    os.environ["QEDGE_IO_PREFER_JSONL"] = "1"

    # Run CLI to mine motifs on SPY 1min with window=20 using golden bars
    result = runner.invoke(
        app,
        [
            "mine",
            "motif",
            "--windows",
            "20",
            "--symbols",
            "SPY",
            "--timeframe",
            "1min",
            "--surrogates",
            "5",
            "--golden-root",
            "tests/data/golden/bronze",
        ],
    )
    assert result.exit_code == 0, result.output

    # Expect cohort outputs under gold/motif for SPY
    canon_glob = "data_lake/gold/motif/symbol=SPY/timeframe=1min/w=20/cohorts.*"
    canon = sorted(glob(canon_glob))
    assert canon, f"Expected cohort output: {canon_glob}"

    sample = canon[0]
    assert sample.endswith(".jsonl")
    with open(sample, "r", encoding="utf-8") as f:
        line = f.readline().strip()
    assert line, "Expected at least one record in cohort output"
    assert "p_value" in line and "motifs" in line, line

    # Expect at least one content-addressed copy under _content
    ca_glob = "data_lake/gold/motif/_content/*/*/cohorts.*"
    ca = sorted(glob(ca_glob))
    assert ca, f"Expected content-addressed copies: {ca_glob}"


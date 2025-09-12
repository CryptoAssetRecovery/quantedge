import os
from glob import glob
from pathlib import Path

from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_m20a_checkpoint_features_then_pair_mine(tmp_path: Path):
    # Prefer JSONL writes to avoid pyarrow dependency
    os.environ["QEDGE_IO_PREFER_JSONL"] = "1"

    # 1) Build minimal market features from golden (SPY 1d)
    res_feat = runner.invoke(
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
    assert res_feat.exit_code == 0, res_feat.output

    # 2) Run pair motif mining on recorded fixtures (Tiingo EOD)
    res_mine = runner.invoke(
        app,
        [
            "mine",
            "motif",
            "--windows",
            "20",
            "--symbols",
            "SPY:IVV",
            "--timeframe",
            "1d",
            "--surrogates",
            "5",
            "--fixtures-root",
            "tests/data/fixtures/tiingo",
        ],
    )
    assert res_mine.exit_code == 0, res_mine.output

    # Assert gold artifacts exist
    canon_glob = "data_lake/gold/motif_pairs/symbolA=SPY/symbolB=IVV/timeframe=1d/w=20/cohorts.*"
    canon = sorted(glob(canon_glob))
    assert canon, f"Expected pair cohort output: {canon_glob}"

    # Assert content-addressed copy exists
    ca_glob = "data_lake/gold/motif_pairs/_content/*/*/cohorts.*"
    ca = sorted(glob(ca_glob))
    assert ca, f"Expected CA copies: {ca_glob}"

    # Assert a manifest was written for mine.motif
    m_glob = "data_lake/registry/manifests/mine.motif.*.json"
    mf = sorted(glob(m_glob))
    assert mf, f"Expected mine.motif manifest: {m_glob}"


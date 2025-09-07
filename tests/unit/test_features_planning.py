from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_features_build_planner_market_defaults():
    # Uses universe defaults from configs/data/symbols.yaml when timeframes omitted
    result = runner.invoke(
        app,
        [
            "features",
            "build",
            "--set",
            "market",
            "--universe",
            "etf_core",
        ],
    )
    assert result.exit_code == 0
    out = result.stdout
    # Action marker preserved for existing tests
    assert "features.build" in out
    # Expect market feature names per plan
    for f in ["ret_1", "ret_5", "rv_20", "dd_60", "z_20"]:
        assert f in out
    # Universe symbols present
    assert "SPY" in out and "QQQ" in out
    # Target root points to silver/features_market
    assert "/silver/features_market" in out
    # Should include a partitions estimate
    assert "total_partitions" in out


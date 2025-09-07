from typer.testing import CliRunner

from qedge.cli.main import app

runner = CliRunner()


def test_build_silver_enforces_backward_asof():
    res = runner.invoke(app, ["data", "build-silver", "--asof", "forward"])  # invalid
    assert res.exit_code != 0
    assert "must be 'backward'" in (res.stderr or res.stdout)


def test_build_silver_enforces_tolerance_bound():
    res = runner.invoke(app, ["data", "build-silver", "--tolerance", "nearest"])  # invalid
    assert res.exit_code != 0
    assert "tolerance must be" in (res.stderr or res.stdout)


def test_build_silver_ok_echo_policy():
    res = runner.invoke(app, ["data", "build-silver", "--market"])  # defaults are valid
    assert res.exit_code == 0
    out = res.stdout
    assert "asof" in out and "backward" in out
    assert "tolerance" in out

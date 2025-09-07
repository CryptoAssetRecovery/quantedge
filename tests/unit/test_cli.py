from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_version_option():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip()


def test_data_ingest_help():
    result = runner.invoke(app, ["data", "ingest", "--help"])
    assert result.exit_code == 0
    assert "--provider" in result.stdout


def test_spreads_pairs_exclusive_error():
    result = runner.invoke(
        app,
        [
            "mine",
            "spreads",
            "--pairs",
            "X:Y",
            "--pairs-file",
            "pairs.csv",
        ],
    )
    assert result.exit_code != 0
    # Typer/Click send usage errors to stderr
    assert "exactly one" in (result.stderr or result.stdout).lower()


def test_spreads_pairs_ok():
    result = runner.invoke(app, ["mine", "spreads", "--pairs", "X:Y,A:B"])
    assert result.exit_code == 0
    assert "mine.spreads" in result.stdout


def test_nonlinear_requires_pairs_file():
    result = runner.invoke(app, ["mine", "nonlinear"])
    assert result.exit_code != 0
    assert "pairs-file is required" in (result.stderr or result.stdout).lower()


def test_nonlinear_ok():
    result = runner.invoke(app, ["mine", "nonlinear", "--pairs-file", "pairs.csv"])
    assert result.exit_code == 0
    assert "mine.nonlinear" in result.stdout


def test_label_triple_barrier_validation():
    result = runner.invoke(
        app,
        [
            "label",
            "triple-barrier",
            "--edge-id",
            "e1",
            "--pt-mult",
            "-1",
        ],
    )
    assert result.exit_code != 0
    assert "must be > 0" in (result.stderr or result.stdout).lower()


def test_validate_cv_bad_value():
    result = runner.invoke(
        app,
        [
            "validate",
            "run",
            "--edge-id",
            "e1",
            "--cv",
            "bad",
        ],
    )
    assert result.exit_code != 0
    assert "must be cpcv|rolling" in (result.stderr or result.stdout).lower()


def test_validate_report_ok():
    result = runner.invoke(app, ["validate", "report", "--edge-id", "e1"])
    assert result.exit_code == 0
    assert "validate.report" in result.stdout


def test_data_build_silver_ok():
    result = runner.invoke(app, ["data", "build-silver", "--market"]) 
    assert result.exit_code == 0
    assert "build-silver" in result.stdout


def test_features_build_ok():
    result = runner.invoke(app, ["features", "build", "--set", "market"]) 
    assert result.exit_code == 0
    assert "features.build" in result.stdout


def test_label_triple_barrier_ok():
    result = runner.invoke(
        app,
        [
            "label",
            "triple-barrier",
            "--edge-id",
            "e1",
            "--pt-mult",
            "1.0",
        ],
    )
    assert result.exit_code == 0
    assert "label.triple-barrier" in result.stdout


def test_registry_happy_paths():
    assert runner.invoke(app, ["registry", "list"]).exit_code == 0
    assert runner.invoke(app, ["registry", "show", "--edge-id", "e1"]).exit_code == 0
    assert (
        runner.invoke(app, ["registry", "diff", "--edge-id", "e1", "--other-id", "e2"]).exit_code
        == 0
    )
    assert (
        runner.invoke(app, ["registry", "promote", "--edge-id", "e1", "--to", "candidate"]).exit_code
        == 0
    )
    assert runner.invoke(app, ["registry", "pause", "--edge-id", "e1"]).exit_code == 0
    assert runner.invoke(app, ["registry", "retire", "--edge-id", "e1"]).exit_code == 0
    assert runner.invoke(app, ["registry", "snapshot"]).exit_code == 0


def test_paper_and_fees_and_monitor_ok():
    assert runner.invoke(app, ["paper", "run"]).exit_code == 0
    assert runner.invoke(app, ["paper", "reconcile"]).exit_code == 0
    assert runner.invoke(app, ["fees", "refresh"]).exit_code == 0
    assert runner.invoke(app, ["fees", "show"]).exit_code == 0
    assert runner.invoke(app, ["monitor", "run"]).exit_code == 0

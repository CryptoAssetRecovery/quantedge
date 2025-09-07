from typer.testing import CliRunner

from qedge.cli.main import app


runner = CliRunner()


def test_root_help_lists_commands():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    out = result.stdout
    # Top-level help should include the major command groups
    for cmd in [
        "data",
        "features",
        "mine",
        "label",
        "validate",
        "registry",
        "paper",
        "fees",
        "monitor",
    ]:
        assert cmd in out
    # And show global options
    for opt in ["--config", "--catalog", "--env-file", "--log-level", "--dry-run"]:
        assert opt in out


def _assert_help_ok(args: list[str], must_contain: list[str] | None = None):
    result = runner.invoke(app, args + ["--help"])
    assert result.exit_code == 0
    out = result.stdout
    assert "Usage:" in out
    for token in must_contain or []:
        assert token in out


def test_group_helps():
    checks = [
        ("data", ["ingest", "validate", "roll-futures", "build-silver"]),
        ("features", ["build"]),
        ("mine", ["motif", "spreads", "nonlinear", "diagnostics"]),
        ("label", ["triple-barrier"]),
        ("validate", ["run", "report"]),
        ("registry", ["init-edge", "list", "show", "diff", "promote", "pause", "retire", "snapshot"]),
        ("paper", ["run", "reconcile"]),
        ("fees", ["refresh", "show"]),
        ("monitor", ["run"]),
    ]
    for group, subs in checks:
        _assert_help_ok([group], subs)


def test_subcommand_helps():
    cases = [
        (["data", "ingest"], ["--provider"]),
        (["data", "validate"], ["--stage"]),
        (["data", "roll-futures"], ["--rule-set"]),
        (["data", "build-silver"], ["--market"]),
        (["features", "build"], ["--set"]),
        (["mine", "motif"], ["--windows"]),
        (["mine", "spreads"], ["--pairs-file"]),
        (["mine", "nonlinear"], ["--bootstrap"]),
        (["mine", "diagnostics"], ["--scales"]),
        (["label", "triple-barrier"], ["--pt-mult"]),
        (["validate", "run"], ["--cv"]),
        (["validate", "report"], ["--format"]),
        (["registry", "init-edge"], ["--out"]),
        (["registry", "list"], ["--status"]),
        (["registry", "show"], ["--edge-id"]),
        (["registry", "diff"], ["--edge-id"]),
        (["registry", "promote"], ["--to"]),
        (["registry", "pause"], ["--edge-id"]),
        (["registry", "retire"], ["--edge-id"]),
        (["registry", "snapshot"], ["--message"]),
        (["paper", "run"], ["--router"]),
        (["paper", "reconcile"], ["--date"]),
        (["fees", "refresh"], ["--source"]),
        (["fees", "show"], ["--instrument"]),
        (["monitor", "run"], ["--rules"]),
    ]
    for args, tokens in cases:
        _assert_help_ok(args, tokens)

